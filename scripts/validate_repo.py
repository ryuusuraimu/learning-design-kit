#!/usr/bin/env python3
"""Check this kit's manifests, bundled links, examples, and offline HTML."""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path


def validate(root: Path) -> list[str]:
    errors: list[str] = []
    skill_root = root / ".agents" / "skills"
    expected = {"slide-studio", "learning-design", "save-slide-style"}
    for name in sorted(expected):
        path = skill_root / name / "SKILL.md"
        if not path.is_file():
            errors.append(f"Missing skill: {name}")
            continue
        text = path.read_text(encoding="utf-8")
        match = re.match(r"\A---\n(.*?)\n---\n(.*)\Z", text, flags=re.S)
        if not match:
            errors.append(f"Invalid frontmatter: {path.relative_to(root)}")
            continue
        front, body = match.groups()
        if not re.search(rf"^name: {re.escape(name)}$", front, flags=re.M):
            errors.append(f"Skill name mismatch: {name}")
        if not re.search(r"^description: .{30,}$", front, flags=re.M):
            errors.append(f"Missing descriptive trigger: {name}")
        if len(body.encode("utf-8")) > 24000 or len(text.splitlines()) > 500:
            errors.append(f"Skill is too long: {name}")
        if "[TODO" in text:
            errors.append(f"Unfinished skill scaffold: {name}")

    documents = [root / "README.md", root / "AGENTS.md"]
    for folder in (skill_root, root / "docs", root / "examples"):
        documents.extend(folder.rglob("*.md"))
    for path in documents:
        if not path.is_file():
            errors.append(f"Missing document: {path.relative_to(root)}")
            continue
        # This kit uses simple inline links; code-fenced command paths are not links.
        content = re.sub(r"(?ms)^```.*?^```\s*$", "", path.read_text(encoding="utf-8"))
        for target in re.findall(r"\[[^\]]*\]\(([^\s)]+)\)", content):
            if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", target) or target.startswith("#"):
                continue
            target = target.split("#", 1)[0]
            resolved = (path.parent / target).resolve()
            if not resolved.is_relative_to(root.resolve()):
                errors.append(f"Link escapes repository: {path.relative_to(root)} -> {target}")
            elif not resolved.exists():
                errors.append(f"Broken link: {path.relative_to(root)} -> {target}")

    try:
        script = skill_root / "save-slide-style" / "scripts" / "save_style.py"
        spec = importlib.util.spec_from_file_location("style_validator", script)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        profile = json.loads((skill_root / "save-slide-style" / "assets" / "style-profile.example.json").read_text())
        if profile.get("user_approved") is not False:
            errors.append("The bundled example must not claim user approval.")
        # Validate structure in memory only. This does not approve or save the example.
        profile["user_approved"] = True
        module.validate_profile(profile)
    except (OSError, ValueError, RuntimeError) as error:
        errors.append(f"Invalid style example: {error}")

    try:
        visual = json.loads((skill_root / "slide-studio" / "assets" / "visual-plan.example.json").read_text())
        for asset in visual["images"]:
            if asset["background"] not in {"transparent", "opaque"}:
                errors.append("Unknown visual background mode.")
            if asset["user_agreement"]["approved"] is not False or asset["model_used"] is not None:
                errors.append("The visual example must remain an ungenerated proposal.")
    except (OSError, ValueError, KeyError, TypeError) as error:
        errors.append(f"Invalid visual plan: {error}")

    for relative in (".agents/skills/slide-studio/assets/deck-shell.html", "examples/cafeteria/index.html"):
        path = root / relative
        if not path.is_file():
            errors.append(f"Missing HTML: {relative}")
            continue
        html = path.read_text(encoding="utf-8")
        if re.search(r"(?:src|href)\s*=\s*['\"](?:https?:)?//", html, flags=re.I):
            errors.append(f"External runtime dependency in {relative}")
        for required in ('lang="ja"', "@media print", "prefers-reduced-motion", 'aria-label="スライド操作"'):
            if required not in html:
                errors.append(f"Missing {required} in {relative}")
    return errors


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    errors = validate(root)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        raise SystemExit(1)
    print("Repository checks passed: 3 skills, bundled links, JSON examples, offline HTML.")
