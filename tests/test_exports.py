"""Offline exports from frozen and synthetic course fixtures."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from pypdf import PdfReader

from scripts.revision_board import build, prepare

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / "examples"


def load(name):
    return json.loads((EX / name).read_text(encoding="utf-8"))


class PrintTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.paper = load("A-v1-print.json")
        self.key = load("A-v1-solutions.json")

    def run_pdf(self, key=True, success=True):
        args = [sys.executable, str(ROOT / "scripts/print_exam.py"), "input.json",
                str(EX / "A-v1.json"), "-o", "out"]
        (self.base / "input.json").write_text(json.dumps(self.paper), encoding="utf-8")
        if key:
            (self.base / "private.json").write_text(json.dumps(self.key), encoding="utf-8")
            args.extend(["--key", "private.json"])
        result = subprocess.run(args, cwd=self.base, capture_output=True, encoding="utf-8",
                                env={**os.environ, "PYTHONUTF8": "1"})
        self.assertEqual(result.returncode == 0, success, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return self.base / "out"

    def test_student_and_key_are_separate(self):
        self.key["solutions"]["Q1"]["note"] = "PRIVATEONLY"
        dest = self.run_pdf()
        for group in ("papers", "keys"):
            doc = PdfReader(dest / group / "A-v1.pdf")
            self.assertAlmostEqual(float(doc.pages[0].mediabox.width), 595.28, places=1)
            self.assertAlmostEqual(float(doc.pages[0].mediabox.height), 841.89, places=1)
            text = "".join(p.extract_text() for p in doc.pages)
            self.assertEqual("PRIVATEONLY" in text, group == "keys")
            self.assertIn("Q2", text)
        self.run_pdf(success=False)

    def test_multiple_pages_paper_only(self):
        self.paper["questions"][0]["lines"] = 75
        dest = self.run_pdf(key=False)
        self.assertFalse((dest / "keys").exists())
        pdf = PdfReader(dest / "papers/A-v1.pdf")
        self.assertGreaterEqual(len(pdf.pages), 3)
        self.assertIn("Q2", pdf.pages[-1].extract_text())

    def test_stops_before_writing_invalid_pair(self):
        self.key["solutions"]["Q2"]["criteria"].pop("Q2a")
        dest = self.run_pdf(success=False)
        self.assertFalse(dest.exists())

    def test_rejects_wrong_duration(self):
        self.paper["minutes"] += 1
        self.run_pdf(success=False)

    def test_rejects_private_fields_in_paper(self):
        self.paper["questions"][0]["answer"] = "spoiler"
        self.run_pdf(success=False)


class BoardTests(unittest.TestCase):
    def setUp(self):
        self.data = load("revision.json")

    def test_archive_links_resolve_to_question(self):
        lines = (EX / "history-demo.md").read_text(encoding="utf-8").splitlines()
        data = prepare(self.data)
        names = {t["id"]: t["name"] for t in data["topics"]}
        for p in data["papers"]:
            for q in p["questions"]:
                line = lines[int(q["loc"][1:])-1]
                self.assertEqual(line, f"- {q['id']} · {names[q['topic']]} · {q['points']} 分")

    def test_history_only_omits_private_fields(self):
        self.data["tasks"][0]["name"] = "private_task"
        self.data["errors"][0]["fix"] = "private_fix"
        self.data["attempts"][0]["id"] = "private_attempt"
        self.data["papers"][0]["questions"][0]["answer"] = "private_answer"
        html = build(self.data, True)
        self.assertNotIn("private_", html)
        self.assertIn("history-demo.md", html)

    def test_text_is_not_executable(self):
        self.data["course"] = "</script><img src=x>"
        html = build(self.data)
        self.assertNotIn(self.data["course"], html)
        self.assertEqual(html.count("</script>"), 1)
        self.assertNotIn("/*DATA*/", html)

    def test_without_history_or_target(self):
        basic = {k:self.data[k] for k in ("course", "topics", "snapshot", "demo")}
        self.assertIsNone(prepare(basic)["target"])
        with self.assertRaises(ValueError):
            prepare(basic, True)

    def test_unknown_marks_and_partial_papers(self):
        self.data["papers"][0]["questions"][0]["points"] = None
        data = prepare(self.data)
        self.assertIsNone(data["papers"][0]["questions"][0]["points"])
        self.assertEqual(sum(p["complete"] for p in data["papers"]), 4)

    def test_rejects_duplicate_question(self):
        items = self.data["papers"][0]["questions"]
        items.append(items[0])
        with self.assertRaises(ValueError):
            prepare(self.data)

    def test_bad_topic_and_marks(self):
        q = self.data["papers"][0]["questions"][0]
        for change in ({"points": -1}, {"points": 5, "topic": "missing"}):
            q.update(change)
            with self.assertRaises(ValueError):
                prepare(self.data)


if __name__ == "__main__":
    unittest.main()
