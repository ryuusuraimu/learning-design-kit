"""Read-only PNG alpha checker regression tests, using only the standard library."""

import binascii
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_asset.py"
SPEC = importlib.util.spec_from_file_location("check_asset_under_test", SCRIPT)
checker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(checker)


def chunk(kind, payload=b""):
    return (struct.pack(">I", len(payload)) + kind + payload
            + struct.pack(">I", binascii.crc32(payload, binascii.crc32(kind)) & 0xFFFFFFFF))


def make_png(width, height, color, rows, *, depth=8, interlace=0, palette=None,
             trns=None, extras=(), compressed=None, filtered=False):
    header = struct.pack(">IIBBBBB", width, height, depth, color, 0, 0, interlace)
    output = checker.PNG_SIGNATURE + chunk(b"IHDR", header)
    if palette is not None:
        output += chunk(b"PLTE", palette)
    if trns is not None:
        output += chunk(b"tRNS", trns)
    output += b"".join(chunk(kind, content) for kind, content in extras)
    raw = b"".join(rows if filtered else [b"\0" + bytes(row) for row in rows])
    output += chunk(b"IDAT", zlib.compress(raw) if compressed is None else compressed)
    return output + chunk(b"IEND")


class CheckAssetTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.folder = Path(self.temporary.name)
        self.path = self.folder / "asset.png"

    def inspect(self, data, mode="transparent"):
        self.path.write_bytes(data)
        return checker.check_asset(self.path, mode)

    def assert_reason(self, report, status, code):
        self.assertFalse(report["ok"])
        self.assertEqual(report["status"], status)
        self.assertIn(code, [error["code"] for error in report["errors"]])
        self.assertEqual(report["checked"], status == "fail")

    def true_transparent_png(self):
        clear = bytes([30, 60, 90, 0])
        subject = bytes([30, 60, 90, 255])
        return make_png(3, 3, 6, [clear * 3, clear + subject + clear, clear * 3])

    def test_true_rgba_transparency_with_interior_bbox_passes(self):
        report = self.inspect(self.true_transparent_png())
        self.assertTrue(report["ok"])
        self.assertTrue(report["checked"])
        self.assertEqual(report["alpha"]["source"], "rgba")
        self.assertEqual(report["alpha"]["fully_transparent_pixels"], 8)
        self.assertEqual(report["alpha"]["opaque_pixels"], 1)
        self.assertEqual(report["bbox"], {"x": 1, "y": 1, "width": 1, "height": 1})
        self.assertEqual(report["warnings"], [])

    def test_checkerboard_painted_into_rgb_is_not_transparency(self):
        rows = [bytes(value for x in range(4) for value in
                      ([230, 230, 230] if (x + y) % 2 else [255, 255, 255])) for y in range(4)]
        report = self.inspect(make_png(4, 4, 2, rows))
        self.assert_reason(report, "fail", "no_transparency")
        self.assertEqual(report["alpha"]["source"], "none")
        self.assertEqual(report["alpha"]["opaque_pixels"], 16)

    def test_checkerboard_with_all_opaque_rgba_is_rejected(self):
        report = self.inspect(make_png(2, 2, 6, [bytes([230, 230, 230, 255, 255, 255, 255, 255]),
                                                   bytes([255, 255, 255, 255, 230, 230, 230, 255])]))
        self.assert_reason(report, "fail", "no_transparency")
        self.assertEqual(report["alpha"]["source"], "rgba")

    def test_all_transparent_rgba_is_rejected(self):
        report = self.inspect(make_png(2, 1, 6, [bytes([255, 255, 255, 0]) * 2]))
        self.assert_reason(report, "fail", "fully_transparent")
        self.assertIsNone(report["bbox"])

    def test_opaque_mode_rejects_partial_and_fully_transparent_pixels(self):
        for alpha in (0, 128):
            with self.subTest(alpha=alpha):
                report = self.inspect(make_png(1, 1, 6, [bytes([10, 20, 30, alpha])]), "opaque")
                self.assert_reason(report, "fail", "not_opaque")

    def test_opaque_rgb_and_rgba_pass(self):
        for color, pixel in ((2, [10, 20, 30]), (6, [10, 20, 30, 255])):
            with self.subTest(color=color):
                report = self.inspect(make_png(1, 1, color, [bytes(pixel)]), "opaque")
                self.assertTrue(report["ok"])
                self.assertEqual(report["warnings"], [])

    def test_grayscale_alpha_is_decoded(self):
        report = self.inspect(make_png(2, 1, 4, [bytes([70, 0, 120, 200])]))
        self.assertTrue(report["ok"])
        self.assertEqual(report["alpha"]["source"], "grayscale_alpha")
        self.assertEqual(report["alpha"]["partially_transparent_pixels"], 1)

    def test_palette_trns_defaults_remaining_entries_to_opaque(self):
        report = self.inspect(make_png(3, 1, 3, [bytes([0, 1, 2])],
                                       palette=bytes([0, 0, 0, 90, 100, 110, 255, 255, 255]),
                                       trns=bytes([0, 128])))
        self.assertTrue(report["ok"])
        self.assertEqual(report["alpha"]["source"], "palette_trns")
        for key in ("fully_transparent_pixels", "partially_transparent_pixels", "opaque_pixels"):
            self.assertEqual(report["alpha"][key], 1)

    def test_palette_without_trns_is_opaque(self):
        report = self.inspect(make_png(2, 1, 3, [bytes([0, 1])], palette=bytes([1, 2, 3, 4, 5, 6])), "opaque")
        self.assertTrue(report["ok"])

    def test_rgb_trns_transparent_color_and_high_bit_masking(self):
        for key in ((1, 2, 3), (0x1101, 0x2202, 0x3303)):
            with self.subTest(key=key):
                report = self.inspect(make_png(2, 1, 2, [bytes([1, 2, 3, 4, 5, 6])], trns=struct.pack(">HHH", *key)))
                self.assertTrue(report["ok"])
                self.assertEqual(report["alpha"]["source"], "rgb_trns")
                self.assertEqual(report["alpha"]["fully_transparent_pixels"], 1)

    def test_grayscale_trns_transparent_sample_and_high_bit_masking(self):
        for key in (42, 0xAB2A):
            with self.subTest(key=key):
                report = self.inspect(make_png(2, 1, 0, [bytes([42, 100])], trns=struct.pack(">H", key)))
                self.assertTrue(report["ok"])
                self.assertEqual(report["alpha"]["source"], "grayscale_trns")

    def test_unused_transparency_key_does_not_count_as_transparency(self):
        report = self.inspect(make_png(1, 1, 2, [bytes([1, 2, 3])], trns=struct.pack(">HHH", 9, 9, 9)))
        self.assert_reason(report, "fail", "no_transparency")

    def test_edge_contact_warns_without_claiming_clipping_or_failing(self):
        clear, visible = bytes([1, 2, 3, 0]), bytes([1, 2, 3, 255])
        report = self.inspect(make_png(3, 3, 6, [clear * 3, visible + clear * 2, clear * 3]))
        self.assertTrue(report["ok"])
        self.assertEqual(report["bbox"], {"x": 0, "y": 1, "width": 1, "height": 1})
        self.assertEqual(report["warnings"][0]["code"], "content_touches_canvas_edge")
        self.assertEqual(report["warnings"][0]["edges"], ["left"])

    def test_all_five_row_filters_using_fixed_encoded_scanlines(self):
        # These hand-calculated rows represent identical 2x2 RGBA pixels.
        # Alpha values are [0, 255] then [128, 255].
        encoded = {
            0: ([5, 20, 40, 0, 10, 30, 60, 255], [8, 25, 50, 128, 50, 60, 70, 255]),
            1: ([5, 20, 40, 0, 5, 10, 20, 255], [8, 25, 50, 128, 42, 35, 20, 127]),
            2: ([5, 20, 40, 0, 10, 30, 60, 255], [3, 5, 10, 128, 40, 30, 10, 0]),
            3: ([5, 20, 40, 0, 8, 20, 40, 255], [6, 15, 30, 128, 41, 33, 15, 64]),
            4: ([5, 20, 40, 0, 5, 10, 20, 255], [3, 5, 10, 128, 40, 30, 10, 0]),
        }
        for filter_type, rows in encoded.items():
            with self.subTest(filter_type=filter_type):
                data = make_png(2, 2, 6, [bytes([filter_type] + row) for row in rows], filtered=True)
                report = self.inspect(data)
                self.assertTrue(report["ok"])
                self.assertEqual(report["alpha"]["fully_transparent_pixels"], 1)
                self.assertEqual(report["alpha"]["partially_transparent_pixels"], 1)
                self.assertEqual(report["alpha"]["opaque_pixels"], 2)

    def test_crc_damage_is_invalid(self):
        data = bytearray(self.true_transparent_png())
        data[-1] ^= 1
        self.assert_reason(self.inspect(bytes(data)), "invalid", "crc_mismatch")

    def test_bad_zlib_stream_is_invalid(self):
        self.assert_reason(self.inspect(make_png(1, 1, 6, [], compressed=b"not-zlib")), "invalid", "invalid_compressed_data")

    def test_short_expanded_data_is_invalid(self):
        self.assert_reason(self.inspect(make_png(2, 1, 6, [bytes([1, 2, 3, 0])])), "invalid", "incomplete_image_data")

    def test_excess_expanded_data_is_invalid(self):
        self.assert_reason(self.inspect(make_png(1, 1, 6, [bytes([1, 2, 3, 0]) * 2])), "invalid", "excess_image_data")

    def test_second_compressed_stream_is_invalid(self):
        compressed = zlib.compress(bytes([0, 1, 2, 3, 0])) + zlib.compress(b"extra")
        self.assert_reason(self.inspect(make_png(1, 1, 6, [], compressed=compressed)), "invalid", "trailing_compressed_data")

    def test_missing_iend_and_truncated_chunk_are_invalid(self):
        self.assert_reason(self.inspect(self.true_transparent_png()[:-12]), "invalid", "missing_iend")
        self.assert_reason(self.inspect(self.true_transparent_png()[:-2]), "invalid", "truncated_chunk")

    def test_extra_data_after_iend_is_invalid(self):
        self.assert_reason(self.inspect(self.true_transparent_png() + b"extra"), "invalid", "trailing_data")

    def test_16_bit_and_packed_bit_depths_are_unsupported(self):
        self.assert_reason(self.inspect(make_png(1, 1, 6, [bytes(8)], depth=16)), "unsupported", "unsupported_bit_depth")
        self.assert_reason(self.inspect(make_png(1, 1, 0, [bytes(1)], depth=1)), "unsupported", "unsupported_bit_depth")

    def test_adam7_interlace_is_unsupported(self):
        self.assert_reason(self.inspect(make_png(1, 1, 6, [bytes(4)], interlace=1)), "unsupported", "unsupported_interlace")

    def test_non_png_is_unsupported(self):
        self.assert_reason(self.inspect(b"GIF89a" + bytes(20)), "unsupported", "unsupported_format")

    def test_apng_is_unsupported(self):
        self.assert_reason(self.inspect(make_png(1, 1, 6, [bytes(4)], extras=[(b"acTL", struct.pack(">II", 2, 0))])),
                           "unsupported", "unsupported_animation")

    def test_unknown_critical_chunk_is_unsupported(self):
        self.assert_reason(self.inspect(make_png(1, 1, 6, [bytes(4)], extras=[(b"ABCD", b"future")])),
                           "unsupported", "unsupported_critical_chunk")

    def test_zero_dimension_and_invalid_filter_are_invalid(self):
        self.assert_reason(self.inspect(make_png(0, 1, 6, [b""])), "invalid", "invalid_dimensions")
        self.assert_reason(self.inspect(make_png(1, 1, 6, [bytes([5, 1, 2, 3, 0])], filtered=True)),
                           "invalid", "invalid_row_filter")

    def test_palette_index_out_of_range_is_invalid(self):
        self.assert_reason(self.inspect(make_png(1, 1, 3, [bytes([1])], palette=bytes([1, 2, 3]), trns=bytes([0]))),
                           "invalid", "invalid_palette_index")

    def test_missing_palette_is_invalid(self):
        self.assert_reason(self.inspect(make_png(1, 1, 3, [bytes([0])])), "invalid", "missing_palette")

    def test_trns_with_alpha_channel_is_invalid(self):
        self.assert_reason(self.inspect(make_png(1, 1, 6, [bytes(4)], trns=bytes([0]))), "invalid", "unexpected_trns")

    def test_consecutive_idat_chunks_are_supported_but_separated_chunks_are_invalid(self):
        header = checker.PNG_SIGNATURE + chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 1, 8, 6, 0, 0, 0))
        packed = zlib.compress(bytes([0, 1, 2, 3, 0, 4, 5, 6, 255]))
        first, second = chunk(b"IDAT", packed[:3]), chunk(b"IDAT", packed[3:])
        self.assertTrue(self.inspect(header + first + second + chunk(b"IEND"))["ok"])
        self.assert_reason(self.inspect(header + first + chunk(b"tEXt", b"Note\0test") + second + chunk(b"IEND")),
                           "invalid", "nonconsecutive_idat")

    def test_unreadable_file_is_unchecked_error(self):
        report = checker.check_asset(self.folder / "missing.png", "transparent")
        self.assert_reason(report, "error", "file_read_error")

    def test_large_dimensions_are_unchecked(self):
        report = self.inspect(make_png(100000, 100000, 6, []))
        self.assert_reason(report, "unsupported", "decoded_size_limit")

    def test_cli_reports_json_exit_status_and_does_not_modify_the_input(self):
        examples = [
            (self.true_transparent_png(), "transparent", 0, "pass"),
            (make_png(1, 1, 6, [bytes([1, 2, 3, 255])]), "transparent", 1, "fail"),
            (make_png(1, 1, 6, [bytes(8)], depth=16), "transparent", 2, "unsupported"),
            (self.true_transparent_png()[:-12], "transparent", 2, "invalid"),
        ]
        for data, mode, exit_code, status in examples:
            with self.subTest(status=status):
                self.path.write_bytes(data)
                digest = hashlib.sha256(data).digest()
                process = subprocess.run([sys.executable, "-B", str(SCRIPT), str(self.path), "--mode", mode],
                                         capture_output=True, text=True, check=False)
                self.assertEqual(process.returncode, exit_code, process.stderr)
                self.assertEqual(json.loads(process.stdout)["status"], status)
                self.assertEqual(process.stderr, "")
                self.assertEqual(hashlib.sha256(self.path.read_bytes()).digest(), digest)

    def test_cli_argument_error_is_json_and_nonzero(self):
        process = subprocess.run([sys.executable, "-B", str(SCRIPT), str(self.path)],
                                 capture_output=True, text=True, check=False)
        self.assertEqual(process.returncode, 2)
        self.assertEqual(json.loads(process.stdout)["errors"][0]["code"], "argument_error")


if __name__ == "__main__":
    unittest.main()
