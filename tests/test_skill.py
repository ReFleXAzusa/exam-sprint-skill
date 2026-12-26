"""End-to-end file extraction, scoring and package consistency tests."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml
from pptx import Presentation
from pptx.util import Inches
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"


def cli(tool, *args, success=True):
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / tool), *map(str, args)],
        capture_output=True, encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1"},
    )
    if (result.returncode == 0) != success or "Traceback" in result.stderr:
        raise AssertionError(f"unexpected result {result.returncode}: {result.stdout} {result.stderr}")
    return result


class ExtractionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.source = self.base / "materials"
        self.source.mkdir()
        self.output = self.base / "index.md"

    def extract(self, success=True):
        return cli("extract_courseware.py", self.source, "-o", self.output, success=success)

    def test_batch_preserves_physical_pages_and_blank_slide(self):
        pdf = Canvas(str(self.source / "a.pdf"))
        pdf.drawString(40, 700, "Page one")
        pdf.showPage()
        pdf.showPage()
        pdf.drawString(40, 700, "Page three")
        pdf.save()
        slides = Presentation()
        slide = slides.slides.add_slide(slides.slide_layouts[6])
        box = slide.shapes.add_textbox(0, 0, Inches(3), Inches(1))
        box.text = "第一讲"
        table = slide.shapes.add_table(1, 2, 0, Inches(1), Inches(4), Inches(1)).table
        table.cell(0, 0).text = "章节"
        table.cell(0, 1).text = "权重"
        slides.slides.add_slide(slides.slide_layouts[6])
        slides.save(str(self.source / "b.PPTX"))
        nested = self.source / "notes"
        nested.mkdir()
        (nested / "c.md").write_text("题型", encoding="utf-8")
        self.extract()
        text = self.output.read_text(encoding="utf-8")
        for item in ["S001 p.1", "Page one", "S001 p.2\n\n**[NO TEXT", "S001 p.3", "Page three",
                     "S002 slide.1", "第一讲", "章节 | 权重", "S002 slide.2\n\n**[NO TEXT",
                     "S003 L1-L1", "L1: 题型"]:
            self.assertIn(item, text)
        self.assertEqual(text.count("SHA-256:"), 3)

    def test_bom_blank_lines_and_nested_fences(self):
        lines = ["主题", "", "~~~~~"] + [""] * 57 + ["结尾"]
        (self.source / "notes.md").write_bytes("\r\n".join(lines).encode("utf-8-sig"))
        self.extract()
        text = self.output.read_text(encoding="utf-8")
        self.assertIn("~~~~~~text\nL1: 主题\nL2: \nL3: ~~~~~", text)
        self.assertIn("L61-L61", text)
        self.assertIn("L61: 结尾", text)

    def test_existing_output_is_untouched(self):
        (self.source / "notes.md").write_bytes(b"new")
        self.output.write_bytes(b"old")
        self.extract(success=False)
        self.assertEqual(self.output.read_bytes(), b"old")

    def test_damaged_batch_leaves_no_partial_output(self):
        (self.source / "a.md").write_bytes(b"first")
        (self.source / "b.pptx").write_bytes(b"broken")
        self.extract(success=False)
        self.assertFalse(self.output.exists())

    def test_empty_directory(self):
        self.extract(success=False)
        self.assertFalse(self.output.exists())

    def test_rejects_output_inside_input_directory(self):
        (self.source / "notes.md").write_text("UNIQUE_MARKER\n", encoding="utf-8")
        nested = self.source / "sub"
        nested.mkdir()
        candidates = [
            self.source / "index-v1.md",
            nested / "index-v1.md",
            self.source / ".." / "materials" / "index-v2.md",
            (self.source / "abs-index.md").resolve(),
        ]
        for out_path in candidates:
            with self.subTest(out_path=out_path):
                res = cli("extract_courseware.py", self.source, "-o", out_path, success=False)
                self.assertIn(".exam-sprint", res.stderr)
                self.assertFalse(out_path.exists())
        self.assertEqual((self.source / "notes.md").read_text(encoding="utf-8"), "UNIQUE_MARKER\n")

    def test_repeated_indexing_to_safe_directory_never_duplicates(self):
        (self.source / "notes.md").write_text("UNIQUE_CONTENT_MARKER\n", encoding="utf-8")
        safe_dir = self.base / ".exam-sprint"
        for version in (1, 2, 3):
            out_path = safe_dir / f"index-v{version}.md"
            cli("extract_courseware.py", self.source, "-o", out_path, success=True)
            content = out_path.read_text(encoding="utf-8")
            self.assertEqual(content.count("UNIQUE_CONTENT_MARKER"), 1)
            self.assertEqual(content.count("SHA-256:"), 1)
            self.assertIn("S001 L1-L1", content)
        self.assertEqual((self.source / "notes.md").read_text(encoding="utf-8"), "UNIQUE_CONTENT_MARKER\n")

    def test_rejects_previously_generated_index_inside_input_dir(self):
        orig = self.source / "a.md"
        orig.write_text("ORIG_MARKER\n", encoding="utf-8")
        # Simulate an index previously written alongside course files via single-file input.
        old_index = self.source / "v0.md"
        cli("extract_courseware.py", orig, "-o", old_index, success=True)
        external_out = self.base / "external-index.md"
        res = cli("extract_courseware.py", self.source, "-o", external_out, success=False)
        self.assertIn("generated source index", res.stderr)
        self.assertFalse(external_out.exists())
        self.assertTrue(old_index.exists())
        self.assertEqual(orig.read_text(encoding="utf-8"), "ORIG_MARKER\n")


class ScoreTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.key = json.loads((EXAMPLES / "A-v1.json").read_text(encoding="utf-8"))
        self.attempt = json.loads((EXAMPLES / "A-v1-try1.json").read_text(encoding="utf-8"))

    def score(self, success=True, raw=None):
        key, attempt = self.base / "key.json", self.base / "attempt.json"
        key.write_text(json.dumps(self.key), encoding="utf-8")
        attempt.write_text(raw or json.dumps(self.attempt), encoding="utf-8")
        return cli("check_scores.py", key, attempt, success=success)

    def test_demo_matches_walkthrough(self):
        result = self.score()
        self.assertIn("TOTAL 14.00/20.00", result.stdout)
        self.assertIn(result.stdout.strip(), (EXAMPLES / "demo-walkthrough.md").read_text(encoding="utf-8"))

    def test_uncertain_transcription(self):
        self.attempt["awards"]["Q2b"] = None
        result = self.score()
        self.assertIn("PENDING 14.00..18.00/20.00", result.stdout)
        self.assertNotIn("TOTAL", result.stdout)

    def test_fractional_credit(self):
        self.attempt["awards"]["Q1a"] = 1.25
        self.assertIn("TOTAL 13.25/20.00", self.score().stdout)

    def test_bad_awards(self):
        for value in [-1, 2.01, "1", True, float("nan"), 1.001]:
            with self.subTest(value=value):
                self.attempt["awards"]["Q1a"] = value
                self.score(success=False)

    def test_wrong_version(self):
        self.attempt["exam"] = "A-v2"
        self.assertIn("mismatch", self.score(False).stderr)

    def test_mismatched_totals(self):
        self.key["total"] = 22
        self.assertIn("exam total", self.score(False).stderr)
        self.key["questions"]["Q1"]["max"] = 12
        self.assertIn("point sum", self.score(False).stderr)

    def test_duplicate_json_key(self):
        result = self.score(False, '{"exam":"A-v1","exam":"A-v2"}')
        self.assertIn("duplicate", result.stderr)

    def test_duplicate_point_across_questions(self):
        points = self.key["questions"]["Q2"]["points"]
        points["Q1a"] = points.pop("Q2a")
        self.assertIn("repeated", self.score(False).stderr)

    def test_missing_or_extra_award(self):
        self.attempt["awards"]["Q3"] = 1
        self.assertIn("unknown", self.score(False).stderr)
        del self.attempt["awards"]["Q1a"]
        self.assertIn("missing", self.score(False).stderr)


class PackageTests(unittest.TestCase):
    def test_frontmatter_and_routing(self):
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(skill.splitlines()), 250)
        self.assertTrue(skill.startswith("---\n"))
        meta = yaml.safe_load(skill.split("---\n", 2)[1])
        self.assertEqual(meta["name"], "exam-sprint-skill")
        self.assertTrue(0 < len(meta["description"].strip()) <= 1024)
        self.assertEqual(meta["license"], "MIT")
        for folder in ["references", "templates"]:
            for path in (ROOT / folder).glob("*.md"):
                self.assertIn(path.relative_to(ROOT).as_posix(), skill)

    def test_relative_links(self):
        for file in [*ROOT.glob("*.md"), *ROOT.glob("*/*.md")]:
            if file.parent.name.startswith("."):
                continue
            for link in re.findall(r"\]\(([^)]+)\)", file.read_text(encoding="utf-8")):
                if link.startswith(("https://", "#")):
                    continue
                target = (file.parent / link.split("#")[0]).resolve()
                self.assertTrue(target.is_relative_to(ROOT) and target.exists(), (file, link))

    def test_paper_is_independent(self):
        paper = (EXAMPLES / "A-v1-paper.md").read_text(encoding="utf-8")
        key = (EXAMPLES / "A-v1-key.md").read_text(encoding="utf-8")
        data = json.loads((EXAMPLES / "A-v1.json").read_text(encoding="utf-8"))
        self.assertNotRegex(paper, r"<!--|<details|\]\(|答案|解析")
        for qid, question in data["questions"].items():
            self.assertIn(qid, paper)
            for point, cap in question["points"].items():
                self.assertNotIn(point, paper)
                self.assertRegex(key, rf"\| {point} \| [^\n]+ \| {cap} \|")


if __name__ == "__main__":
    unittest.main()
