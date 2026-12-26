"""Exercise the notes export path independently from exam grading."""
from pathlib import Path
import tempfile
import unittest

from pypdf import PdfReader
from scripts.print_notes import browser_path, export, render


class NotesTests(unittest.TestCase):
    def test_table_and_math(self):
        doc = render("# Plan\n\n| Topic | Time |\n|---|---|\n| Revise | 15 |\n\n$Q_0=\\frac{F}{p-v}$")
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
