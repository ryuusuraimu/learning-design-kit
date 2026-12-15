#!/usr/bin/env python3
"""Optional local consistency checks and comparison gallery; no network or AI calls."""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
from pathlib import Path
from urllib.parse import quote


class Invalid(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise Invalid(message)


def obj(value, field):
    require(isinstance(value, dict), f"{field}: expected object")
    return value


def nonempty(value, field):
    require(isinstance(value, str) and bool(value.strip()), f"{field}: missing text")
    return value


def identifier(value, field):
    value = nonempty(value, field)
    require(re.fullmatch(r"[a-zA-Z0-9_-]{1,48}", value), f"{field}: invalid ID")
    return value


def local_file(root, value):
    value = nonempty(value, "path")
    rel = Path(value)
    require(not rel.is_absolute() and not re.search(r"[\\:\x00-\x1f]", value)
            and ".." not in rel.parts, f"unsafe path: {value}")
    path = root / rel
    require(path.resolve().is_relative_to(root.resolve()) and path.is_file(),
            f"missing or unsafe file: {value}")
    require(not any((root / Path(*rel.parts[:i])).is_symlink() for i in range(1, len(rel.parts)+1)),
            f"symlink not supported: {value}")
    return path


def digest(path):
    with path.open("rb") as fh:
        return hashlib.file_digest(fh, "sha256").hexdigest() if hasattr(hashlib, "file_digest") else _digest(fh)


def _digest(fh):
    h = hashlib.sha256()
    for block in iter(lambda: fh.read(1024 * 1024), b""):
        h.update(block)
    return h.hexdigest()


def candidate_file(root, phase, round_id, candidate):
    path = local_file(root, candidate["path"])
    require(path.parent == root / "design-exploration" / phase / round_id
            and path.stem == candidate["id"], "candidate path must match its phase/round/ID")
    with path.open("rb") as fh:
        magic = fh.read(32)
    ext = path.suffix.lower()
    image = ((ext == ".png" and magic.startswith(b"\x89PNG\r\n\x1a\n") and magic[12:16] == b"IHDR")
             or (ext in {".jpg", ".jpeg"} and magic.startswith(b"\xff\xd8\xff"))
             or (ext == ".webp" and magic[:4] == b"RIFF" and magic[8:12] == b"WEBP"))
    # Header check only. Opening/visual validation is still required.
    require(image or (ext == ".html" and candidate["source"] == "html"),
            f"unsupported/mismatched file type: {path.name}")
    require(candidate["source"] == "html" or image, "native/teacher candidates must be image files")
    return path


def validate_round(root, state, phase, *, approved=False):
    round_data = obj(state.get(phase), phase)
    round_id = identifier(round_data.get("round"), phase + ".round")
    require(round_data.get("content_revision") == state.get("content_revision"),
            f"{phase}: stale content revision")
    candidates = round_data.get("candidates")
    require(isinstance(candidates, list), f"{phase}: candidates must be a list")
    standard = state["mode"] == "standard"
    require(len(candidates) == 4 if standard else 2 <= len(candidates) <= 4,
            f"{phase}: standard is 4 candidates; compact is 2–4")
    seen, ready = set(), {}
    for c in candidates:
        c = obj(c, "candidate")
        cid = identifier(c.get("id"), "candidate ID")
        require(cid in {"A", "B", "C", "D"} and cid not in seen, "duplicate or invalid candidate ID")
        seen.add(cid)
        nonempty(c.get("direction"), "direction")
        source = c.get("source")
        require(source in ("native", "teacher", "html"), "invalid candidate source")
        require(not standard or source == "native", "non-native comparisons require agreed compact mode")
        nonempty(c.get("model_actual"), "model_actual (use unknown when unknown)")
        status = c.get("status")
        require(status in ("planned", "failed", "ready"), "invalid candidate status")
        if status != "ready":
            require(c.get("path") is None and c.get("reviewed") is False, "unready candidate claims output")
            if status == "failed":
                nonempty(c.get("note"), "failure reason")
            continue
        require(c.get("reviewed") is True, "ready candidate lacks actual visual review")
        path = candidate_file(root, phase, round_id, c)
        sha = digest(path)
        require(sha not in [v[1] for v in ready.values()], "duplicate candidate bytes")
        ready[cid] = (path, sha)
    selection = round_data.get("approval")
    if selection is not None or approved:
        selection = obj(selection, phase + ".approval")
        require(len(ready) >= (4 if standard else 2), f"{phase}: not enough reviewed candidates")
        require(all(c["status"] != "planned" for c in candidates), "pending candidate remains")
        require(selection.get("round") == round_id, f"{phase}: stale approval round")
        cid = selection.get("id")
        require(cid in ready, f"{phase}: selected candidate not ready")
        require(selection.get("sha256") == ready[cid][1], f"{phase}: approved image changed")
        nonempty(selection.get("reason"), f"{phase}: approval reason")
        # This is caller-recorded student agreement, not authenticated consent.
        require(selection.get("user_approved") is True, f"{phase}: student approval missing")
    return round_data, ready


def revision_ref(round_data):
    ap = round_data["approval"]
    return {"round": ap["round"], "id": ap["id"], "sha256": ap["sha256"]}


def approved_files(root, value, required, prefix):
    data = obj(value, prefix)
    identifier(data.get("revision"), prefix + ".revision")
    require(data.get("user_approved") is True, prefix + ": student approval missing")
    nonempty(data.get("reason"), prefix + ".reason")
    files = obj(data.get("files"), prefix + ".files")
    require(set(required).issubset(files), prefix + ": required files missing")
    for path, sha in files.items():
        require(digest(local_file(root, path)) == sha, prefix + ": approved file changed: " + path)
    return data


def validate(root, state, gate=None):
    root = root.resolve()
    state = obj(state, "state")
    require(type(state.get("schema_version")) is int and state["schema_version"] in (1, 2), "invalid schema version")
    require(state.get("mode") in ("standard", "compact"), "invalid mode")
    identifier(state.get("content_revision"), "content_revision")
    if state["mode"] == "compact":
        agree = obj(state.get("compact_agreement"), "compact_agreement")
        require(agree.get("user_approved") is True, "compact mode not approved")
        nonempty(agree.get("reason"), "compact reason")
    cover, _ = validate_round(root, state, "cover", approved=bool(gate or state.get("body")))
    if gate == "cover" and state.get("body") is None:
        return
    if state.get("body") is None:
        require(gate not in ("body", "design", "production"), "body round missing")
        require(state.get("design") is None and state.get("plan") is None, "downstream without body")
        return
    body, _ = validate_round(root, state, "body", approved=gate in ("body", "design", "production") or bool(state.get("design")))
    require(body.get("cover_ref") == revision_ref(cover), "body refers to stale cover approval")
    if state.get("design") is None:
        require(gate not in ("design", "production"), "design system missing")
        require(state.get("plan") is None, "plan without design")
        return
    design = approved_files(root, state["design"],
                            ["DESIGN.md", "design-system/tokens.css", "design-system/layouts.css",
                             "design-system/prototype.html"] + (["CREATIVE_DIRECTION.md", "DESIGN_SAMPLE.md"] if state["schema_version"] == 2 else []), "design")
    require(design.get("content_revision") == state["content_revision"], "stale design content")
    require(design.get("cover_ref") == revision_ref(cover)
            and design.get("body_ref") == revision_ref(body), "design refers to stale selection")
    if state.get("plan") is None:
        require(gate != "production", "slide plan missing")
        return
    plan = approved_files(root, state["plan"], ["SLIDE_PLAN.md", "OUTLINE.md"] + (["RESEARCH.md", "CONTENT_PLAN.md"] if state["schema_version"] == 2 else []), "plan")
    if state["schema_version"] == 2:
        identifier(state.get("final_content_revision"), "final_content_revision")
        require(plan.get("final_content_revision") == state["final_content_revision"], "stale final content")
    require(plan.get("content_revision") == state["content_revision"]
            and plan.get("design_revision") == design["revision"], "stale slide plan")


def gallery(root, state, phase):
    root = root.resolve()
    validate(root, state)
    round_data, ready = validate_round(root, state, phase)
    folder = root / "design-exploration" / phase / round_data["round"]
    require(folder.resolve().is_relative_to(root) and not any(p.is_symlink() for p in (folder, folder.parent, folder.parent.parent)), "unsafe gallery folder")
    folder.mkdir(parents=True, exist_ok=True)
    cards = []
    for c in round_data["candidates"]:
        title = html.escape(c["id"] + " — " + c["direction"])
        note = html.escape(c.get("note", "") or " ")
        body = "<p>未生成 / 生成失敗</p>"
        if c["id"] in ready:
            path = ready[c["id"]][0]
            url = quote(path.name)
            if path.suffix.lower() == ".html":
                body = f'<a href="{url}">HTML試作を開く</a>'
            else:
                body = f'<a href="{url}"><img src="{url}" alt="{title}"></a>'
        cards.append(f'<article><h2>{title}</h2>{body}<p>{html.escape(c["source"])} · {html.escape(c["status"])} · {note}</p></article>')
    page = '''<!doctype html><html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>デザイン比較</title><style>
    *{box-sizing:border-box}body{margin:0;padding:clamp(12px,3vw,40px);font:16px/1.5 system-ui,sans-serif;background:#f5f5f4;color:#222}main{max-width:1440px;margin:auto}h1{font-size:clamp(24px,4vw,38px);margin:0}section{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,380px),1fr));gap:20px}article{background:white;border:1px solid #ddd;padding:14px;min-width:0}h2{font-size:18px;margin:0 0 10px}img{width:100%;aspect-ratio:16/9;object-fit:contain;background:#eee;display:block}a{color:#005a80}p{overflow-wrap:anywhere}</style><main><h1>デザイン比較</h1><p>画像をクリックして原寸を確認。採用案のIDと理由をチャットで伝えてください。</p><section>''' + "".join(cards) + "</section></main></html>"
    output = folder / "review.html"
    require(not output.is_symlink(), "refusing symlink output")
    output.write_text(page, encoding="utf-8")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--gate", choices=("cover", "body", "design", "production"))
    group.add_argument("--gallery", choices=("cover", "body"))
    args = parser.parse_args()
    try:
        root = args.project.resolve()
        state = json.loads(local_file(root, "EXPLORATION.json").read_text(encoding="utf-8"))
        if args.gallery:
            print(gallery(root, state, args.gallery))
        else:
            validate(root, state, args.gate)
            print("State consistency passed (not image quality or authenticated approval).")
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.exit(1, f"Not ready: {exc}\n")


if __name__ == "__main__":
    main()
