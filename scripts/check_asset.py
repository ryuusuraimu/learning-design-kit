#!/usr/bin/env python3
"""Inspect PNG transparency without editing the input image.

Usage: python3 scripts/check_asset.py IMAGE.png --mode transparent|opaque

Supported inputs are static, non-interlaced, 8-bit PNGs of color types 0, 2,
3, 4, and 6, including tRNS transparency. All five PNG row filters are decoded.
Other formats, bit depths, APNG, and interlacing are reported as unsupported.
Input and decoded scanlines are each limited to 128 MiB by this small verifier.

The JSON result contains ok, status, checked, image, alpha, bbox, warnings,
and errors. Exit codes are 0 for a pass, 1 for a decoded image that fails the
requested mode, and 2 for an unsupported, invalid, or unreadable image.
Warnings do not change a passing exit code. A bbox is measured over pixels
whose alpha is greater than zero. Contact with a canvas edge is only a warning:
an image cannot reveal whether the original subject continued beyond its edge.

This is an alpha check, not a visual quality, subject, or color-profile review.
PNG reference: https://www.w3.org/TR/png-3/
"""

from __future__ import annotations

import argparse
import binascii
import json
from pathlib import Path
import struct
import sys
import zlib


PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
MAX_INPUT_BYTES = 128 * 1024 * 1024
MAX_DECODED_BYTES = 128 * 1024 * 1024
CHANNELS = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}
VALID_DEPTHS = {0: (1, 2, 4, 8, 16), 2: (8, 16), 3: (1, 2, 4, 8),
                4: (8, 16), 6: (8, 16)}


class AssetError(Exception):
    """A failed or unavailable check with a stable machine-readable reason."""

    def __init__(self, status: str, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code


def _invalid(code: str, message: str) -> None:
    raise AssetError("invalid", code, message)


def _unsupported(code: str, message: str) -> None:
    raise AssetError("unsupported", code, message)


def _parse_png(data: bytes) -> tuple[dict, bytes, bytes | None, int | None]:
    if not data.startswith(PNG_SIGNATURE):
        if len(data) < len(PNG_SIGNATURE) and PNG_SIGNATURE.startswith(data):
            _invalid("truncated_signature", "PNGのヘッダーが途中で切れています。")
        _unsupported("unsupported_format", "PNG以外の形式は未対応のため未確認です。")

    position = len(PNG_SIGNATURE)
    info = None
    palette_entries = None
    transparency = None
    idat = []
    seen_idat = False
    idat_closed = False
    seen_iend = False

    while position < len(data):
        if len(data) - position < 12:
            _invalid("truncated_chunk", "PNGチャンクが途中で切れています。")
        length = struct.unpack_from(">I", data, position)[0]
        kind = data[position + 4:position + 8]
        end = position + 12 + length
        if length > 0x7FFFFFFF or end > len(data):
            _invalid("invalid_chunk_length", "PNGチャンクの長さが不正です。")
        if not all(65 <= byte <= 90 or 97 <= byte <= 122 for byte in kind):
            _invalid("invalid_chunk_type", "PNGチャンク名が不正です。")
        if kind[2] & 32:
            _invalid("invalid_reserved_bit", "PNGチャンク名の予約ビットが不正です。")
        payload = data[position + 8:position + 8 + length]
        expected_crc = struct.unpack_from(">I", data, position + 8 + length)[0]
        actual_crc = binascii.crc32(payload, binascii.crc32(kind)) & 0xFFFFFFFF
        if expected_crc != actual_crc:
            _invalid("crc_mismatch", f"{kind.decode('ascii')}チャンクのCRCが一致しません。")
        position = end

        if info is None and kind != b"IHDR":
            _invalid("missing_ihdr", "先頭のPNGチャンクがIHDRではありません。")
        if seen_idat and kind != b"IDAT":
            idat_closed = True

        if kind == b"IHDR":
            if info is not None or length != 13:
                _invalid("invalid_ihdr", "IHDRが重複しているか、長さが不正です。")
            width, height, depth, color, compression, filtering, interlace = struct.unpack(
                ">IIBBBBB", payload
            )
            if not (0 < width <= 0x7FFFFFFF and 0 < height <= 0x7FFFFFFF):
                _invalid("invalid_dimensions", "画像の幅または高さが不正です。")
            if color not in VALID_DEPTHS or depth not in VALID_DEPTHS[color]:
                _invalid("invalid_color_format", "PNGの色形式とビット深度の組合せが不正です。")
            if depth != 8:
                _unsupported("unsupported_bit_depth", "8bit以外のPNGは未対応のため未確認です。")
            if compression != 0 or filtering != 0:
                _unsupported("unsupported_encoding", "この圧縮方式またはフィルター方式は未対応です。")
            if interlace == 1:
                _unsupported("unsupported_interlace", "インタレースPNGは未対応のため未確認です。")
            if interlace != 0:
                _invalid("invalid_interlace", "PNGのインタレース値が不正です。")
            if (width * CHANNELS[color] + 1) * height > MAX_DECODED_BYTES:
                _unsupported("decoded_size_limit", "展開後のサイズが検査上限128MiBを超えるため未確認です。")
            info = {"format": "PNG", "width": width, "height": height,
                    "bit_depth": depth, "color_type": color, "interlace": interlace}
        elif kind == b"PLTE":
            if palette_entries is not None or seen_idat or transparency is not None:
                _invalid("invalid_palette_order", "PLTEが重複しているか、順序が不正です。")
            if info["color_type"] in (0, 4) or length == 0 or length > 768 or length % 3:
                _invalid("invalid_palette", "PLTEの形式が不正です。")
            palette_entries = length // 3
        elif kind == b"tRNS":
            if transparency is not None or seen_idat:
                _invalid("invalid_trns_order", "tRNSが重複しているか、画像データの後にあります。")
            color = info["color_type"]
            if color in (4, 6):
                _invalid("unexpected_trns", "アルファチャンネル付きPNGにtRNSは使用できません。")
            if color == 0 and length != 2 or color == 2 and length != 6:
                _invalid("invalid_trns_length", "tRNSの長さが不正です。")
            if color == 3 and (palette_entries is None or length > palette_entries):
                _invalid("invalid_palette_trns", "tRNSがPLTEより前にあるか、パレット数を超えています。")
            transparency = payload
        elif kind == b"IDAT":
            if idat_closed:
                _invalid("nonconsecutive_idat", "IDATチャンクが連続していません。")
            if info["color_type"] == 3 and palette_entries is None:
                _invalid("missing_palette", "パレット形式のPNGにPLTEがありません。")
            seen_idat = True
            idat.append(payload)
        elif kind == b"IEND":
            if length != 0 or not seen_idat:
                _invalid("invalid_iend", "IENDが不正か、画像データがありません。")
            if position != len(data):
                _invalid("trailing_data", "IENDの後に余分なデータがあります。")
            seen_iend = True
            break
        elif kind in (b"acTL", b"fcTL", b"fdAT"):
            _unsupported("unsupported_animation", "APNGの全フレーム検査は未対応のため未確認です。")
        elif not kind[0] & 32:
            _unsupported("unsupported_critical_chunk", f"未対応の必須チャンク {kind.decode('ascii')} があります。")

    if not seen_iend:
        _invalid("missing_iend", "PNGの終端IENDがありません。")
    return info, b"".join(idat), transparency, palette_entries


def _paeth(left: int, above: int, upper_left: int) -> int:
    prediction = left + above - upper_left
    distances = (abs(prediction - left), abs(prediction - above), abs(prediction - upper_left))
    if distances[0] <= distances[1] and distances[0] <= distances[2]:
        return left
    if distances[1] <= distances[2]:
        return above
    return upper_left


def _unfilter(filtered: bytes, previous: bytearray, channels: int, filter_type: int) -> bytearray:
    if filter_type > 4:
        _invalid("invalid_row_filter", "未定義のPNG行フィルターが使われています。")
    row = bytearray(filtered)
    if filter_type == 0:
        return row
    for index in range(len(row)):
        left = row[index - channels] if index >= channels else 0
        above = previous[index]
        upper_left = previous[index - channels] if index >= channels else 0
        if filter_type == 1:
            predictor = left
        elif filter_type == 2:
            predictor = above
        elif filter_type == 3:
            predictor = (left + above) // 2
        else:
            predictor = _paeth(left, above, upper_left)
        row[index] = (row[index] + predictor) & 255
    return row


def _inspect_alpha(info: dict, compressed: bytes, trns: bytes | None,
                   palette_entries: int | None) -> tuple[dict, dict | None]:
    width, height, color = info["width"], info["height"], info["color_type"]
    channels = CHANNELS[color]
    stride = width * channels
    expected = (stride + 1) * height
    inflater = zlib.decompressobj()
    try:
        raw = inflater.decompress(compressed, expected + 1)
    except zlib.error as exc:
        _invalid("invalid_compressed_data", f"PNG画像データを展開できません。{exc}")
    if len(raw) > expected or inflater.unconsumed_tail:
        _invalid("excess_image_data", "展開後の画像データがIHDRの寸法を超えています。")
    if not inflater.eof or len(raw) != expected:
        _invalid("incomplete_image_data", "画像データが不足しているか、圧縮ストリームが途中で切れています。")
    if inflater.unused_data:
        _invalid("trailing_compressed_data", "PNGの圧縮ストリームの後に余分なデータがあります。")

    source = {4: "grayscale_alpha", 6: "rgba"}.get(color, "none")
    transparent_key = None
    alpha_table = None
    if trns is not None:
        source = {0: "grayscale_trns", 2: "rgb_trns", 3: "palette_trns"}[color]
        if color == 3:
            alpha_table = trns + bytes([255]) * (palette_entries - len(trns))
        else:
            # PNG 3 requires decoders to mask unused high bits in 8-bit tRNS samples.
            transparent_key = bytes(value & 255 for value in struct.unpack(
                ">H" if color == 0 else ">HHH", trns
            ))

    previous = bytearray(stride)
    transparent = opaque = partial = 0
    minimum, maximum = 255, 0
    x_min, y_min, x_max, y_max = width, height, -1, -1
    for y in range(height):
        offset = y * (stride + 1)
        row = _unfilter(raw[offset + 1:offset + 1 + stride], previous, channels, raw[offset])
        previous = row
        if color == 6:
            alpha = bytes(row[3::4])
        elif color == 4:
            alpha = bytes(row[1::2])
        elif color == 3:
            if any(index >= palette_entries for index in row):
                _invalid("invalid_palette_index", "PLTEに存在しないパレット番号があります。")
            alpha = bytes(alpha_table[index] for index in row) if alpha_table is not None else bytes([255]) * width
        elif transparent_key is not None:
            alpha = bytes(0 if row[index:index + channels] == transparent_key else 255
                          for index in range(0, stride, channels))
        else:
            alpha = bytes([255]) * width

        zeros, full = alpha.count(0), alpha.count(255)
        transparent += zeros
        opaque += full
        partial += width - zeros - full
        minimum, maximum = min(minimum, min(alpha)), max(maximum, max(alpha))
        if zeros < width:
            left = next(index for index, value in enumerate(alpha) if value)
            right = width - 1 - next(index for index, value in enumerate(reversed(alpha)) if value)
            x_min, x_max = min(x_min, left), max(x_max, right)
            y_min, y_max = min(y_min, y), y

    bbox = None if x_max < 0 else {"x": x_min, "y": y_min,
                                  "width": x_max - x_min + 1, "height": y_max - y_min + 1}
    return {"source": source, "minimum": minimum, "maximum": maximum,
            "fully_transparent_pixels": transparent, "partially_transparent_pixels": partial,
            "opaque_pixels": opaque, "total_pixels": width * height}, bbox


def _base_result(path: str, mode: str) -> dict:
    return {"ok": False, "status": "error", "checked": False, "path": path, "mode": mode,
            "image": None, "alpha": None, "bbox": None, "warnings": [], "errors": []}


def check_asset(path: str | Path, mode: str) -> dict:
    """Return a JSON-serializable report. Never modify the supplied file."""
    result = _base_result(str(path), mode)
    if mode not in ("transparent", "opaque"):
        result["errors"].append({"code": "invalid_mode", "message": "modeはtransparentまたはopaqueを指定してください。"})
        return result
    try:
        with Path(path).open("rb") as handle:
            data = handle.read(MAX_INPUT_BYTES + 1)
        if len(data) > MAX_INPUT_BYTES:
            _unsupported("input_size_limit", "ファイルが検査上限128MiBを超えるため未確認です。")
        info, compressed, trns, palette_entries = _parse_png(data)
        result["image"] = info
        alpha, bbox = _inspect_alpha(info, compressed, trns, palette_entries)
        result.update(checked=True, alpha=alpha, bbox=bbox)
        if mode == "transparent":
            if alpha["minimum"] == 255:
                result["errors"].append({"code": "no_transparency", "message": "全画素が不透明です。透明背景の条件を満たしません。"})
            elif alpha["maximum"] == 0:
                result["errors"].append({"code": "fully_transparent", "message": "全画素が透明で、表示される内容がありません。"})
            if bbox is not None and alpha["minimum"] < 255:
                edges = []
                if bbox["x"] == 0:
                    edges.append("left")
                if bbox["y"] == 0:
                    edges.append("top")
                if bbox["x"] + bbox["width"] == info["width"]:
                    edges.append("right")
                if bbox["y"] + bbox["height"] == info["height"]:
                    edges.append("bottom")
                if edges:
                    result["warnings"].append({"code": "content_touches_canvas_edge", "edges": edges,
                        "message": "非透明画素が画像端に触れています。切れがないか目視確認してください。画像外の内容は判定できません。"})
        elif alpha["minimum"] < 255:
            result["errors"].append({"code": "not_opaque", "message": "透明または半透明の画素があります。不透明画像の条件を満たしません。"})
        result["ok"] = not result["errors"]
        result["status"] = "pass" if result["ok"] else "fail"
    except AssetError as exc:
        result["status"] = exc.status
        result["errors"].append({"code": exc.code, "message": str(exc)})
    except OSError as exc:
        result["errors"].append({"code": "file_read_error", "message": str(exc)})
    return result


class JsonArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        result = _base_result("", "")
        result["errors"].append({"code": "argument_error", "message": message})
        print(json.dumps(result, ensure_ascii=False, indent=2))
        self.exit(2)


def main(argv: list[str] | None = None) -> int:
    parser = JsonArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("image", help="検査するPNGのパス。入力画像は変更しません。")
    parser.add_argument("--mode", required=True, choices=("transparent", "opaque"), help="要求する背景の透過条件")
    args = parser.parse_args(argv)
    result = check_asset(args.image, args.mode)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result["ok"]:
        return 0
    return 1 if result["checked"] else 2


if __name__ == "__main__":
    sys.exit(main())
