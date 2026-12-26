"""Exercise the notes export path independently from exam grading."""
from pathlib import Path
import tempfile
import unittest

from pypdf import PdfReader
from scripts.print_notes import browser_path, export, render


class NotesTests(unittest.TestCase):
    def test_followups_go_to_chat_before_pdf_export(self):
        with tempfile.TemporaryDirectory() as folder:
            draft = Path(folder) / "diagnosis.md"
            pdf = draft.with_suffix(".pdf")
            for prompt in ("## 三、还需要你补充的信息", "**请补充以下信息**",
                           "## 补充信息（请回复）", "- 请告诉我你的考试日期",
                           "## Information needed from you"):
                with self.subTest(prompt=prompt):
                    text = "# 诊断\n\nT3 讲义缺失。\n\n" + prompt + "\n\n考试日期？"
                    draft.write_text(text, encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, "chat reply"):
                        export(draft, pdf)
                    self.assertFalse(pdf.exists())
                    self.assertEqual(draft.read_text(encoding="utf-8"), text)

    def test_keep_evidence_and_study_questions(self):
        doc = render("# 诊断报告\n\n目标分 80，T3 讲义缺失。\n\n"
                     "## 闭卷自测\n\n为什么定积分可以为负？\n\n- 请补充下列证明中的空缺。")
        for part in ("目标分 80", "T3 讲义缺失", "为什么定积分可以为负？", "补充下列证明"):
            self.assertIn(part, doc)

    def test_table_and_math(self):
        doc = render("# Plan\n\n| Topic | Time |\n|---|---|\n| Revise | 15 |\n\n$x_0=\\frac{1}{2}$")
        self.assertIn("<table>", doc)
        self.assertIn("<mfrac>", doc)
        self.assertIn("<msub>", doc)

    def test_no_external_content(self):
        html = render('[source](https://example.org/private)\n\n<script>alert(0)</script>')
        self.assertNotIn("example.org", html)
        self.assertNotIn("<script>", html)
        with self.assertRaises(ValueError):
            render("![image](https://example.org/image.png)")

    def test_existing_pdf_survives(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "notes.pdf"
            path.write_bytes(b"previous")
            with self.assertRaises(FileExistsError):
                export(path.with_suffix(".md"), path)
            self.assertEqual(path.read_bytes(), b"previous")

    def test_end_to_end_when_browser_available(self):
        try:
            browser_path()
        except ValueError:
            self.skipTest("no browser")
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source, output = root / "demo.md", root / "demo.pdf"
            sample = "# Revision plan\n\n## Chapter 1\n\nStudy the formula $x^2$.\n"
            source.write_text(sample, encoding="utf-8")
            self.assertEqual(export(source, output), 1)
            self.assertEqual(source.read_text(encoding="utf-8"), sample)
            page = PdfReader(output).pages[0]
            self.assertIn("Revision plan", page.extract_text())
            self.assertAlmostEqual(float(page.mediabox.width), 595, delta=2)
