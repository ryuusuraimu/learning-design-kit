"""Behavioral tests for the approved-profile save script using only stdlib."""

from __future__ import annotations

import copy
import errno
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


SCRIPT = (
    Path(__file__).resolve().parents[1]
    / ".agents" / "skills" / "save-slide-style" / "scripts" / "save_style.py"
)
SPEC = importlib.util.spec_from_file_location("save_style", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
save_style = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(save_style)


def sample_profile() -> dict:
    return {
        "schema_version": 1,
        "name": "clear-seminar",
        "description": "大学の短い説明スライドに、落ち着いた配色と明確な見出しを使う。",
        "user_approved": True,
        "design": {
            "palette": {"background": "#F8F6EF", "text": "#19212B", "accent": "#B85027"},
            "typography": {
                "intent": "後方の席からも見出しと数値を読める大きさにする。",
                "font_families": ["Noto Sans JP", "Yu Gothic"],
                "fallback": ["system-ui", "sans-serif"],
            },
            "layouts": ["大きい見出しと短い本文", "左に説明、右に図"],
            "tone": "落ち着きがあり、学生に話しかける言葉を使う。",
            "spacing": {"unit_px": 8, "generous": True},
        },
        "image_direction": {
            "intent": "説明する対象の関係が分かる画像を必要な箇所に使う。",
            "prompt_template": "対象、構図、色、使う場所を含めて指示する。",
            "avoid": ["文字を画像に埋め込む", "意味のない飾り"],
        },
        "writing_rules": ["見出しに、そのページの結論を書く。"],
        "quality_checks": ["ブラウザで重なり、文字切れ、対比を確認する。"],
        "preferred_contexts": ["大学の講義", "短い研究紹介"],
        "avoid_contexts": [],
        "decisions": [{"choice": "強調色を一色にする。", "reason": "重要な箇所がすぐ見つかる。"}],
    }


class SaveStyleTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="save-style-test-")
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.project = self.base / "project"
        self.project.mkdir()
        self.profile_file = self.base / "approved.json"
        self.write_profile(sample_profile())

    def write_profile(self, value: dict) -> None:
        self.profile_file.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")

    def output_files(self, target: Path) -> set[str]:
        return {str(path.relative_to(target)).replace(os.sep, "/") for path in target.rglob("*") if path.is_file()}

    def create_link(self, target: Path, link: Path, *, directory: bool = True) -> None:
        try:
            link.symlink_to(target, target_is_directory=directory)
        except (NotImplementedError, OSError) as error:
            self.skipTest(f"Symlink creation is unavailable in this environment: {error}")

    def test_creates_self_contained_skill_from_only_selected_profile(self) -> None:
        (self.project / "slides.html").write_text("PRIVATE DECK CONTENT", encoding="utf-8")
        (self.project / "chat.log").write_text("PRIVATE CHAT CONTENT", encoding="utf-8")
        (self.project / "original.png").write_bytes(b"PRIVATE IMAGE CONTENT")
        (self.project / "BRIEF.md").write_text("PRIVATE CURRENT BRIEF", encoding="utf-8")
        (self.project / "RESEARCH.md").write_text("PRIVATE CURRENT RESEARCH", encoding="utf-8")
        target = save_style.save_style(self.profile_file, self.project)
        self.assertEqual(target, self.project / ".agents" / "skills" / "personal-clear-seminar")
        self.assertEqual(
            self.output_files(target),
            {"SKILL.md", "references/style.json", "references/design.md",
             "references/image-prompts.md", "references/usage.md"},
        )
        saved = json.loads((target / "references/style.json").read_text(encoding="utf-8"))
        expected_profile = sample_profile()
        expected_profile["name"] = "personal-clear-seminar"
        self.assertEqual(saved, expected_profile)
        all_text = "\n".join(path.read_text(encoding="utf-8") for path in target.rglob("*") if path.is_file())
        for prohibited in (
            "PRIVATE DECK CONTENT", "PRIVATE CHAT CONTENT", "PRIVATE IMAGE CONTENT",
            "PRIVATE CURRENT BRIEF", "PRIVATE CURRENT RESEARCH", str(self.base),
        ):
            self.assertNotIn(prohibited, all_text)

    def test_workflow_orders_clarification_and_research_before_design_and_prototyping(self) -> None:
        files = save_style.build_skill_files(sample_profile())
        phases = re.findall(r"^## (\d+)\. (.+)$", files["SKILL.md"], flags=re.MULTILINE)
        self.assertEqual([number for number, _ in phases], ["1", "2", "3", "4", "5", "6"])
        # These are workflow roles, not snapshots of the wording within a phase.
        # Moving design or prototyping ahead of research must fail this contract.
        required_order = (r"用途.*確認", r"回答.*確認", r"調査", r"根拠.*設計", r"試作.*検証", r"保存")
        for (_, heading), role in zip(phases, required_order):
            self.assertRegex(heading, role)
        # Reference guides must lead back to the complete workflow after a move.
        for reference in ("references/design.md", "references/usage.md"):
            links = re.findall(r"\[[^\]]+\]\(([^)]+)\)", files[reference])
            resolved = {
                os.path.normpath(os.path.join(os.path.dirname(reference), link)).replace(os.sep, "/")
                for link in links
            }
            self.assertIn("SKILL.md", resolved)
            self.assertTrue(resolved.issubset(files))

    def test_validate_only_checks_without_creating_any_directories(self) -> None:
        target = save_style.save_style(self.profile_file, self.project, validate_only=True)
        self.assertEqual(target.name, "personal-clear-seminar")
        self.assertEqual(list(self.project.iterdir()), [])

    def test_existing_personal_prefix_is_not_duplicated(self) -> None:
        profile = sample_profile()
        profile["name"] = "personal-clear-seminar"
        self.write_profile(profile)
        target = save_style.save_style(self.profile_file, self.project)
        self.assertEqual(target.name, "personal-clear-seminar")

    def test_approval_must_be_the_boolean_true(self) -> None:
        for value in (False, None, "true", 1, [], {}):
            with self.subTest(value=value):
                profile = sample_profile()
                profile["user_approved"] = value
                self.write_profile(profile)
                with self.assertRaises(save_style.StyleError):
                    save_style.save_style(self.profile_file, self.project)
        profile = sample_profile()
        del profile["user_approved"]
        self.write_profile(profile)
        with self.assertRaises(save_style.StyleError):
            save_style.save_style(self.profile_file, self.project)
        self.assertEqual(list(self.project.iterdir()), [])

    def test_collision_preserves_all_existing_files_and_refuses_validation(self) -> None:
        target = save_style.save_style(self.profile_file, self.project)
        before = {str(path): path.read_bytes() for path in target.rglob("*") if path.is_file()}
        for validate_only in (False, True):
            with self.subTest(validate_only=validate_only):
                with self.assertRaisesRegex(save_style.StyleError, "already exists"):
                    save_style.save_style(self.profile_file, self.project, validate_only=validate_only)
        after = {str(path): path.read_bytes() for path in target.rglob("*") if path.is_file()}
        self.assertEqual(before, after)

    def test_empty_existing_directory_and_file_are_both_collisions(self) -> None:
        parent = self.project / ".agents" / "skills"
        parent.mkdir(parents=True)
        target = parent / "personal-clear-seminar"
        target.mkdir()
        with self.assertRaisesRegex(save_style.StyleError, "already exists"):
            save_style.save_style(self.profile_file, self.project)
        target.rmdir()
        target.write_text("keep", encoding="utf-8")
        with self.assertRaisesRegex(save_style.StyleError, "already exists"):
            save_style.save_style(self.profile_file, self.project)
        self.assertEqual(target.read_text(encoding="utf-8"), "keep")

    def test_path_traversal_and_nonportable_names_are_rejected(self) -> None:
        for name in ("../escape", "x/../../escape", r"x\..\escape", "/absolute",
                     r"C:\escape", "two--hyphens", "Uppercase", " has-space",
                     "personal-", ".", "a" * 57):
            with self.subTest(name=name):
                profile = sample_profile()
                profile["name"] = name
                self.write_profile(profile)
                with self.assertRaises(save_style.StyleError):
                    save_style.save_style(self.profile_file, self.project)
        self.assertEqual(list(self.project.iterdir()), [])

    def test_symlinked_output_components_are_rejected_without_outside_writes(self) -> None:
        for component in ("agents", "skills", "target"):
            with self.subTest(component=component):
                project = self.base / f"project-{component}"
                project.mkdir()
                outside = self.base / f"outside-{component}"
                outside.mkdir()
                sentinel = outside / "keep.txt"
                sentinel.write_text("unchanged", encoding="utf-8")
                if component == "agents":
                    link = project / ".agents"
                elif component == "skills":
                    (project / ".agents").mkdir()
                    link = project / ".agents" / "skills"
                else:
                    (project / ".agents" / "skills").mkdir(parents=True)
                    link = project / ".agents" / "skills" / "personal-clear-seminar"
                self.create_link(outside, link)
                for validate_only in (True, False):
                    with self.assertRaisesRegex(save_style.StyleError, "link|junction"):
                        save_style.save_style(self.profile_file, project, validate_only=validate_only)
                self.assertEqual(list(outside.iterdir()), [sentinel])
                self.assertEqual(sentinel.read_text(encoding="utf-8"), "unchanged")

    def test_dangling_target_symlink_is_rejected(self) -> None:
        parent = self.project / ".agents" / "skills"
        parent.mkdir(parents=True)
        link = parent / "personal-clear-seminar"
        outside = self.base / "not-created"
        self.create_link(outside, link)
        with self.assertRaisesRegex(save_style.StyleError, "link|junction"):
            save_style.save_style(self.profile_file, self.project)
        self.assertFalse(outside.exists())
        self.assertTrue(link.is_symlink())

    def test_symlinked_project_and_profile_are_rejected(self) -> None:
        linked_project = self.base / "linked-project"
        self.create_link(self.project, linked_project)
        with self.assertRaisesRegex(save_style.StyleError, "link|junction"):
            save_style.save_style(self.profile_file, linked_project)
        linked_profile = self.base / "linked-profile.json"
        self.create_link(self.profile_file, linked_profile, directory=False)
        with self.assertRaises(save_style.StyleError):
            save_style.save_style(linked_profile, self.project)
        self.assertEqual(list(self.project.iterdir()), [])

    def test_types_empty_values_and_missing_fields_are_rejected(self) -> None:
        invalid = []
        for key in save_style.REQUIRED_FIELDS:
            profile = sample_profile()
            del profile[key]
            invalid.append((f"missing {key}", profile))
        for field, value in (
            ("schema_version", True), ("description", " "), ("design", []),
            ("image_direction", ""), ("writing_rules", [""]), ("quality_checks", "check"),
            ("preferred_contexts", []), ("avoid_contexts", [" "]), ("decisions", []),
            ("approved_by", ""), ("approval_note", None),
        ):
            profile = sample_profile()
            profile[field] = value
            invalid.append((field, profile))
        for field, value in (
            ("palette", {"text": "navy"}), ("typography", {"intent": "readable"}),
            ("layouts", "one-column"), ("tone", ""), ("spacing", {"unit": float("inf")}),
        ):
            profile = sample_profile()
            profile["design"][field] = value
            invalid.append((f"design.{field}", profile))
        profile = sample_profile()
        profile["decisions"] = [{"choice": "Blue", "reason": ""}]
        invalid.append(("empty decision reason", profile))
        profile = sample_profile()
        profile["slide_content"] = "should not be an accepted top-level input"
        invalid.append(("unknown input", profile))
        for label, profile in invalid:
            with self.subTest(case=label):
                with self.assertRaises(save_style.StyleError):
                    save_style.validate_profile(profile)

    def test_duplicate_json_keys_and_nonstandard_numbers_are_rejected(self) -> None:
        for raw in (
            '{"schema_version":1,"schema_version":1}',
            '{"user_approved":false,"user_approved":true}',
            '{"value":NaN}',
            '{"value":Infinity}',
        ):
            with self.subTest(raw=raw):
                self.profile_file.write_text(raw, encoding="utf-8")
                with self.assertRaises(save_style.StyleError):
                    save_style.load_profile(self.profile_file)

    def test_invalid_unicode_and_excessive_size_are_rejected(self) -> None:
        profile = sample_profile()
        profile["writing_rules"] = ["\ud800"]
        self.profile_file.write_text(json.dumps(profile, ensure_ascii=True), encoding="utf-8")
        with self.assertRaises(save_style.StyleError):
            save_style.load_profile(self.profile_file)
        self.profile_file.write_bytes(b" " * (save_style.MAX_PROFILE_BYTES + 1))
        with self.assertRaisesRegex(save_style.StyleError, "size limit"):
            save_style.load_profile(self.profile_file)

    def test_profile_strings_are_not_executed_and_frontmatter_is_quoted(self) -> None:
        marker = self.base / "must-not-exist"
        profile = sample_profile()
        profile["description"] = '文字列 "quoted": true # comments'
        profile["image_direction"]["prompt_template"] = f"$(touch {marker}) ~~~ \n---\nname: injected"
        profile["approval_note"] = "このプロフィールだけを保存してよい。"
        self.write_profile(profile)
        target = save_style.save_style(self.profile_file, self.project)
        self.assertFalse(marker.exists())
        lines = (target / "SKILL.md").read_text(encoding="utf-8").splitlines()
        self.assertEqual(json.loads(lines[2].removeprefix("description: ")), profile["description"])
        saved = json.loads((target / "references/style.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["image_direction"]["prompt_template"], profile["image_direction"]["prompt_template"])
        image_text = (target / "references/image-prompts.md").read_text(encoding="utf-8")
        self.assertIn("~~~~json\n", image_text)
        self.assertEqual(saved["approval_note"], profile["approval_note"])

    def test_moved_skill_has_only_resolvable_internal_references(self) -> None:
        original = save_style.save_style(self.profile_file, self.project)
        moved = self.base / "different project" / "portable-skill"
        moved.parent.mkdir()
        shutil.move(str(original), moved)
        shutil.rmtree(self.project)
        self.profile_file.unlink()
        links = []
        for document in moved.rglob("*.md"):
            text = document.read_text(encoding="utf-8")
            self.assertNotIn(str(self.project), text)
            for destination in re.findall(r"\[[^\]]+\]\(([^)]+)\)", text):
                self.assertFalse(Path(destination).is_absolute())
                target = (document.parent / destination).resolve()
                target.relative_to(moved.resolve())
                self.assertTrue(target.is_file(), destination)
                links.append(destination)
        self.assertGreaterEqual(len(links), 4)
        self.assertEqual(
            json.loads((moved / "references/style.json").read_text(encoding="utf-8"))["schema_version"], 1
        )

    def test_portable_fallback_creates_the_same_self_contained_outputs(self) -> None:
        with mock.patch.object(save_style, "_supports_directory_fds", return_value=False):
            target = save_style.save_style(self.profile_file, self.project)
        self.assertEqual(len(self.output_files(target)), 5)
        saved = json.loads((target / "references/style.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["name"], "personal-clear-seminar")

    def test_skill_entrypoint_is_written_after_all_references_are_complete(self) -> None:
        files = save_style.build_skill_files(sample_profile())
        references = (
            "references/style.json", "references/design.md",
            "references/image-prompts.md", "references/usage.md",
        )
        engines = [("portable", save_style._write_portably)]
        if save_style._supports_directory_fds():
            engines.append(("directory-fds", save_style._write_with_directory_fds))
        original_open = os.open
        original_path_open = Path.open

        for label, writer in engines:
            with self.subTest(engine=label):
                project = self.base / label
                project.mkdir()
                target = project / ".agents" / "skills" / "personal-clear-seminar"
                written_names = []

                def before_write(path):
                    filename = Path(path).name
                    if filename == "SKILL.md":
                        for reference in references:
                            self.assertEqual(
                                (target / reference).read_text(encoding="utf-8"), files[reference]
                            )
                    written_names.append(filename)

                def recording_open(path, flags, *arguments, **keywords):
                    if flags & os.O_CREAT:
                        before_write(path)
                    return original_open(path, flags, *arguments, **keywords)

                def recording_path_open(path, mode="r", *arguments, **keywords):
                    if mode == "x":
                        before_write(path)
                    return original_path_open(path, mode, *arguments, **keywords)

                with mock.patch.object(os, "open", recording_open), mock.patch.object(
                    Path, "open", recording_path_open
                ):
                    writer(project, "personal-clear-seminar", files)
                self.assertEqual(len(written_names), 5)
                self.assertEqual(written_names[-1], "SKILL.md")
                self.assertEqual(set(written_names[:-1]), {Path(name).name for name in references})

    def test_write_failure_removes_its_partial_skill_and_preserves_other_files(self) -> None:
        engines = [("portable", save_style._write_portably)]
        if save_style._supports_directory_fds():
            engines.append(("directory-fds", save_style._write_with_directory_fds))
        original_open = os.open
        original_path_open = Path.open

        def failing_open(path, *arguments, **keywords):
            if os.fspath(path) == "design.md":
                raise OSError(errno.ENOSPC, "simulated write failure")
            return original_open(path, *arguments, **keywords)

        def failing_path_open(path, *arguments, **keywords):
            if path.name == "design.md":
                raise OSError(errno.ENOSPC, "simulated write failure")
            return original_path_open(path, *arguments, **keywords)

        for label, writer in engines:
            with self.subTest(engine=label):
                project = self.base / label
                project.mkdir()
                sentinel = project / "keep.txt"
                sentinel.write_text("keep", encoding="utf-8")
                patches = (
                    mock.patch.object(Path, "open", failing_path_open)
                    if label == "portable"
                    else mock.patch.object(os, "open", failing_open)
                )
                with patches:
                    with self.assertRaisesRegex(OSError, "simulated write failure"):
                        writer(
                            project, "personal-interrupted",
                            {"SKILL.md": "partial", "references/design.md": "cannot write"},
                        )
                self.assertFalse((project / ".agents/skills/personal-interrupted").exists())
                self.assertEqual(sentinel.read_text(encoding="utf-8"), "keep")

    def test_cli_validate_and_save_work_from_an_unrelated_working_directory(self) -> None:
        elsewhere = self.base / "elsewhere"
        elsewhere.mkdir()
        command = [
            sys.executable, str(SCRIPT), "--profile", str(self.profile_file),
            "--project", str(self.project),
        ]
        checked = subprocess.run(command + ["--validate-only"], cwd=elsewhere, capture_output=True, text=True)
        self.assertEqual(checked.returncode, 0, checked.stderr)
        self.assertIn("Would create", checked.stdout)
        self.assertFalse((self.project / ".agents").exists())
        saved = subprocess.run(command, cwd=elsewhere, capture_output=True, text=True)
        self.assertEqual(saved.returncode, 0, saved.stderr)
        self.assertIn("Saved style", saved.stdout)
        repeated = subprocess.run(command, cwd=elsewhere, capture_output=True, text=True)
        self.assertEqual(repeated.returncode, 2)
        self.assertIn("already exists", repeated.stderr)

    def test_utf8_bom_input_and_optional_metadata_are_supported(self) -> None:
        profile = sample_profile()
        profile["approved_by"] = "ユーザー"
        self.profile_file.write_bytes(b"\xef\xbb\xbf" + json.dumps(profile, ensure_ascii=False).encode("utf-8"))
        target = save_style.save_style(self.profile_file, self.project)
        content = (target / "references/style.json").read_bytes()
        self.assertFalse(content.startswith(b"\xef\xbb\xbf"))
        self.assertEqual(json.loads(content)["approved_by"], "ユーザー")

    def test_validation_does_not_mutate_the_supplied_profile(self) -> None:
        profile = sample_profile()
        before = copy.deepcopy(profile)
        validated = save_style.validate_profile(profile)
        validated["design"]["palette"]["text"] = "#000000"
        self.assertEqual(profile, before)


if __name__ == "__main__":
    unittest.main()
