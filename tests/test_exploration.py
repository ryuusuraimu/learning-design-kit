import copy
import json
import tempfile
import unittest
from pathlib import Path

from scripts.exploration import Invalid, digest, gallery, revision_ref, validate

EXAMPLE = Path(__file__).resolve().parents[1] / ".agents/skills/slide-studio/assets/exploration-state.example.json"


class ExplorationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.state = json.loads(EXAMPLE.read_text())

    def write(self, path, text=b"file"):
        p = self.root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text)
        return digest(p)

    def ready(self, phase):
        r = self.state[phase]
        for c in r["candidates"]:
            filename = f'design-exploration/{phase}/{r["round"]}/{c["id"]}.png'
            # Header-only fixture, not a generated or decoded image.
            self.write(filename, b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" + c["id"].encode() + phase.encode())
            c.update(status="ready", path=filename, reviewed=True)
        a = r["candidates"][0]
        r["approval"] = dict(round=r["round"], id=a["id"], sha256=digest(self.root / a["path"]),
                             user_approved=True, reason="student chose A")

    def body(self):
        self.ready("cover")
        b = copy.deepcopy(self.state["cover"])
        b["approval"] = None
        b["cover_ref"] = revision_ref(self.state["cover"])
        for c in b["candidates"]:
            c.update(status="planned", reviewed=False, path=None)
        self.state["body"] = b
        self.ready("body")

    def production(self):
        self.body()
        filenames = ["DESIGN.md", "design-system/tokens.css", "design-system/layouts.css",
                     "design-system/prototype.html"]
        self.state["design"] = dict(revision="d01", content_revision="c01", user_approved=True, reason="yes",
            cover_ref=revision_ref(self.state["cover"]), body_ref=revision_ref(self.state["body"]),
            files={f: self.write(f) for f in filenames})
        self.state["plan"] = dict(revision="p01", content_revision="c01", design_revision="d01",
            user_approved=True, reason="yes", files={f: self.write(f) for f in ["OUTLINE.md", "SLIDE_PLAN.md"]})

    def test_example_is_unapproved(self):
        validate(self.root, self.state)
        with self.assertRaises(Invalid):
            validate(self.root, self.state, "cover")

    def test_cover_gate(self):
        self.ready("cover")
        validate(self.root, self.state, "cover")
        with self.assertRaises(Invalid):
            validate(self.root, self.state, "production")

    def test_missing_candidate(self):
        self.ready("cover")
        (self.root / self.state["cover"]["candidates"][1]["path"]).unlink()
        with self.assertRaises(Invalid):
            validate(self.root, self.state, "cover")

    def test_incomplete_four_rejected(self):
        self.ready("cover")
        self.state["cover"]["candidates"][3].update(status="failed", reviewed=False, path=None, note="quota")
        with self.assertRaises(Invalid):
            validate(self.root, self.state, "cover")

    def test_duplicate_images_rejected(self):
        self.ready("cover")
        a, b = self.state["cover"]["candidates"][:2]
        self.write(b["path"], (self.root / a["path"]).read_bytes())
        with self.assertRaises(Invalid):
            validate(self.root, self.state, "cover")

    def test_changed_approved_image_rejected(self):
        self.ready("cover")
        a = self.root / self.state["cover"]["candidates"][0]["path"]
        a.write_bytes(a.read_bytes() + b"changed")
        with self.assertRaises(Invalid):
            validate(self.root, self.state, "cover")

    def test_no_student_approval(self):
        self.ready("cover")
        self.state["cover"]["approval"]["user_approved"] = False
        with self.assertRaises(Invalid):
            validate(self.root, self.state, "cover")

    def test_compact_needs_consent(self):
        self.state["mode"] = "compact"
        with self.assertRaises(Invalid):
            validate(self.root, self.state)
        self.state["compact_agreement"] = {"user_approved": True, "reason": "quota"}
        self.state["cover"]["candidates"] = self.state["cover"]["candidates"][:2]
        self.ready("cover")
        validate(self.root, self.state, "cover")

    def test_body_honors_cover_reference(self):
        self.body()
        validate(self.root, self.state, "body")
        self.state["body"]["cover_ref"]["id"] = "D"
        with self.assertRaises(Invalid):
            validate(self.root, self.state, "body")

    def test_production_gate(self):
        self.production()
        validate(self.root, self.state, "production")
        self.write("SLIDE_PLAN.md", b"unapproved change")
        with self.assertRaises(Invalid):
            validate(self.root, self.state, "production")

    def test_design_changes_invalidate_plan(self):
        self.production()
        self.state["design"]["revision"] = "d02"
        with self.assertRaises(Invalid):
            validate(self.root, self.state, "production")

    def test_missing_design_files(self):
        self.production()
        self.state["design"]["files"].pop("design-system/prototype.html")
        with self.assertRaises(Invalid):
            validate(self.root, self.state, "production")

    def test_path_traversal(self):
        self.ready("cover")
        self.state["cover"]["candidates"][0]["path"] = "../A.png"
        with self.assertRaises(Invalid):
            validate(self.root, self.state, "cover")

    def test_gallery_escapes_and_shows_paths(self):
        self.ready("cover")
        self.state["cover"]["candidates"][0]["note"] = "<script>alert(1)</script>"
        result = gallery(self.root, self.state, "cover")
        page = result.read_text()
        self.assertIn('src="A.png"', page)
        self.assertNotIn("<script>", page)
        self.assertIn("&lt;script&gt;", page)

    def test_gallery_planned_candidates(self):
        page = gallery(self.root, self.state, "cover").read_text()
        self.assertNotIn("<img", page)
        self.assertEqual(page.count("未生成 / 生成失敗"), 4)


if __name__ == "__main__":
    unittest.main()
