"""Offline exports from frozen and synthetic course fixtures."""
import io
import json
import os
from pathlib import Path
import re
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


def positioned_fragments(pdf: PdfReader) -> list[tuple[int, float, float, str]]:
    """Return (page_index, x, y, text) for every non-empty drawn text fragment."""
    items: list[tuple[int, float, float, str]] = []
    for page_idx, page in enumerate(pdf.pages):
        def visitor(text, cm, tm, font_dict, font_size):
            if text and text.strip():
                items.append((page_idx, float(tm[4]), float(tm[5]), text))
        page.extract_text(visitor_text=visitor)
    return items


def reconstruct_column(fragments: list[tuple[int, float, float, str]],
                       x_min: float, x_max: float) -> str:
    """Reassemble wrapped text fragments belonging to a single vertical column region."""
    selected = [
        (pg, y, x, txt.strip())
        for pg, x, y, txt in fragments
        if x_min <= x <= x_max and 48.0 <= y <= 780.0
    ]
    selected.sort(key=lambda item: (item[0], -round(item[1], 1), item[2]))
    return "".join(txt for _, _, _, txt in selected)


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

    def test_english_json_lang_preserves_chinese_content(self):
        self.paper.update(lang="en", title="Calculus I (高等数学)")
        dest = self.run_pdf()
        for group, label in (("papers", "Student Paper"), ("keys", "Grading Key")):
            text = PdfReader(dest / group / "A-v1.pdf").pages[0].extract_text()
            self.assertIn(label, text)
            self.assertIn("高等数学", text)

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

    def test_long_titles_point_ids_and_high_decimal_scores(self):
        from decimal import Decimal
        from scripts import print_exam

        self.paper["title"] = "高等数学（上）2026秋季期末仿真模拟卷A"
        self.paper["questions"][0]["title"] = "复合函数高阶求导、隐函数微分与空间曲线切线法平面综合计算题"
        self.paper["questions"][1]["title"] = "Definite Integral 定积分与几何面积分段讨论综合题（Mixed EN/CN）"
        rubric = load("A-v1.json")
        rubric["total"] = 118.25
        rubric["questions"]["Q1"]["max"] = 108.25
        rubric["questions"]["Q1"]["points"]["Q10-step1-a"] = 100.25
        del rubric["questions"]["Q1"]["points"]["Q1a"]
        self.key["solutions"]["Q1"]["criteria"]["Q10-step1-a"] = self.key["solutions"]["Q1"]["criteria"].pop("Q1a")

        rubric_path = self.base / "rubric.json"
        rubric_path.write_text(json.dumps(rubric, ensure_ascii=False), encoding="utf-8")
        paper_path = self.base / "paper.json"
        paper_path.write_text(json.dumps(self.paper, ensure_ascii=False), encoding="utf-8")
        key_path = self.base / "key.json"
        key_path.write_text(json.dumps(self.key, ensure_ascii=False), encoding="utf-8")
        out_dir = self.base / "long-out"
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts/print_exam.py"), str(paper_path), str(rubric_path),
             "--key", str(key_path), "-o", str(out_dir)],
            cwd=self.base, capture_output=True, encoding="utf-8",
            env={**os.environ, "PYTHONUTF8": "1"},
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("Traceback", result.stderr)

        paper_pdf = PdfReader(out_dir / "papers/A-v1.pdf")
        key_pdf = PdfReader(out_dir / "keys/A-v1.pdf")
        paper_frags = positioned_fragments(paper_pdf)
        key_frags = positioned_fragments(key_pdf)
        for pg, x, y, _ in paper_frags + key_frags:
            self.assertGreaterEqual(x, print_exam.X - 1.0, f"left margin overflow on page {pg}: x={x}")
            self.assertLessEqual(x, print_exam.RIGHT + 1.0, f"right margin overflow on page {pg}: x={x}")

        paper_compact = re.sub(r"\s+", "", "".join(p.extract_text() for p in paper_pdf.pages))
        key_compact = re.sub(r"\s+", "", "".join(p.extract_text() for p in key_pdf.pages))
        key_pid_col = reconstruct_column(key_frags, print_exam.X - 1.0, print_exam.X + 125.0)
        key_score_col = reconstruct_column(key_frags, print_exam.RIGHT - 95.0, print_exam.RIGHT + 1.0)
        self.assertIn("高等数学（上）2026秋季期末仿真模拟卷A", paper_compact)
        self.assertIn("空间曲线切线法平面综合计算题", paper_compact)
        self.assertIn("DefiniteIntegral定积分与几何面积分段讨论综合题（MixedEN/CN）", paper_compact)
        self.assertIn("Q10-step1-a", key_pid_col)
        self.assertIn("100.25分", re.sub(r"\s+", "", key_score_col))
        self.assertNotIn("Q10-step1-a", paper_compact)
        self.assertEqual(print_exam.positive(Decimal("20")), True)

    def test_multipage_long_exam_and_wrapping_point_ids(self):
        from scripts import print_exam

        rubric = {"exam": "LONG-v1", "total": 100, "questions": {}}
        paper = {
            "exam": "LONG-v1",
            "title": "Calculus I 高等数学（上）2026秋季期末综合模拟试卷 A 卷（中英文混合超长标题测试）",
            "minutes": 100,
            "instructions": "请写出完整推导步骤，保留精确值。",
            "questions": [],
        }
        key = {"exam": "LONG-v1", "solutions": {}}
        for idx in range(1, 6):
            qid = f"Q{idx}"
            pid1 = f"Q{idx}-long-rubric-point-step-alpha"
            pid2 = f"Q{idx}-b"
            rubric["questions"][qid] = {"max": 20, "points": {pid1: 12.5, pid2: 7.5}}
            paper["questions"].append({
                "id": qid,
                "title": f"第 {idx} 题 综合推导与计算 Mixed EN/CN Question Title {idx}",
                "minutes": 20,
                "lines": 18,
                "body": f"设函数 f(x) = xⁿ + e⁻ˣ，结合 H₂O 与 SO₄²⁻ 速率模型讨论 function，derivative，integration 的性质（题 {idx}）。",
            })
            key["solutions"][qid] = {
                "source": f"讲义 lec{idx}.pdf p.{idx}",
                "steps": f"第 {idx} 题标准推导过程，包含 x²、x³、xⁿ、e⁻ˣ 等记号。",
                "criteria": {
                    pid1: "正确写出主要推导步骤并保留完整条件。",
                    pid2: "代入数值完成最终计算并核对单位。",
                },
                "note": "等价解法同样给分。",
            }
        for name, data in (("p.json", paper), ("r.json", rubric), ("k.json", key)):
            (self.base / name).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

        def verify_pair(paper_pdf: PdfReader, key_pdf: PdfReader):
            self.assertGreaterEqual(len(paper_pdf.pages), 3)
            self.assertGreaterEqual(len(key_pdf.pages), 2)
            self.assertIn("Q5", paper_pdf.pages[-1].extract_text())
            key_frags = positioned_fragments(key_pdf)
            for pg, x, y, _ in key_frags:
                self.assertGreaterEqual(x, print_exam.X - 1.0)
                self.assertLessEqual(x, print_exam.RIGHT + 1.0)
            pid_col = reconstruct_column(key_frags, print_exam.X - 1.0, print_exam.X + 125.0)
            score_col = re.sub(r"\s+", "", reconstruct_column(key_frags, print_exam.RIGHT - 95.0, print_exam.RIGHT + 1.0))
            for idx in range(1, 6):
                self.assertIn(f"Q{idx}-long-rubric-point-step-alpha", pid_col)
                self.assertIn(f"Q{idx}-b", pid_col)
            self.assertIn("12.5分", score_col)
            self.assertIn("7.5分", score_col)

        out_dir = self.base / "multi-out"
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts/print_exam.py"),
             str(self.base / "p.json"), str(self.base / "r.json"),
             "--key", str(self.base / "k.json"), "-o", str(out_dir)],
            cwd=self.base, capture_output=True, encoding="utf-8",
            env={**os.environ, "PYTHONUTF8": "1"},
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        verify_pair(PdfReader(out_dir / "papers/LONG-v1.pdf"), PdfReader(out_dir / "keys/LONG-v1.pdf"))

        # Verify CID fallback path independently of host-installed TrueType fonts.
        _, _, pdfmetrics, UnicodeCIDFont, _, _, _ = print_exam._reportlab()
        pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
        p_dec = print_exam.read(self.base / "p.json")
        r_dec = print_exam.read(self.base / "r.json")
        k_dec = print_exam.read(self.base / "k.json")
        cid_paper = PdfReader(io.BytesIO(print_exam.Booklet(p_dec, r_dec, ("STSong-Light", "STSong-Light")).render()))
        cid_key = PdfReader(io.BytesIO(print_exam.Booklet(p_dec, r_dec, ("STSong-Light", "STSong-Light"), k_dec).render()))
        verify_pair(cid_paper, cid_key)

    def test_print_exam_cli_help_without_reportlab(self):
        res = subprocess.run(
            [sys.executable, "-S", str(ROOT / "scripts/print_exam.py"), "--help"],
            capture_output=True, encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1"},
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("usage:", res.stdout.lower())

    def test_english_exam_auto_and_explicit_lang(self):
        from scripts import print_exam

        en_paper = {
            "exam": "EN-v1",
            "title": "Calculus I: Fall 2026 Final Practice Exam A (Chain Rule & Integrals)",
            "minutes": 25,
            "instructions": "Show all derivation steps clearly. Keep exact symbolic values for x², xⁿ, and e⁻ˣ.",
            "questions": [
                {
                    "id": "Q1",
                    "title": "Chain Rule Derivative and Tangent Line Equation",
                    "minutes": 10,
                    "lines": 8,
                    "body": "Let f(x) = (2x + 1)³. Find f′(x), evaluate f′(1), and write the tangent line at x = 1.",
                },
                {
                    "id": "Q2",
                    "title": "Definite Integral vs. Geometric Area on a Sign-Changing Interval",
                    "minutes": 15,
                    "lines": 10,
                    "body": "Let g(x) = 2x − 2 on [0, 3]. Find the zero, compute the definite integral, and find the total geometric area.",
                },
            ],
        }
        en_rubric = {
            "exam": "EN-v1",
            "total": 20,
            "questions": {
                "Q1": {"max": 10, "points": {"Q1a": 4, "Q1b": 6}},
                "Q2": {"max": 10, "points": {"Q2a": 4, "Q2b": 6}},
            },
        }
        en_key = {
            "exam": "EN-v1",
            "solutions": {
                "Q1": {
                    "source": "notes.md L1-2 / syllabus.md L1",
                    "steps": "Let u = 2x + 1, so u′ = 2 and f′(x) = 6(2x + 1)². At x = 1, f′(1) = 54 and f(1) = 27.",
                    "criteria": {
                        "Q1a": "Applies chain rule correctly with inner derivative factor 2.",
                        "Q1b": "Evaluates slope 54 and writes tangent line y − 27 = 54(x − 1).",
                    },
                    "note": "Equivalent polynomial expansion receives full credit.",
                },
                "Q2": {
                    "source": "notes.md L3-4 / syllabus.md L2",
                    "steps": "Zero at x = 1. Integral is F(3) − F(0) = 3; split-interval area is |−1| + 4 = 5.",
                    "criteria": {
                        "Q2a": "Finds root x = 1 and antiderivative F(x) = x² − 2x.",
                        "Q2b": "Splits at x = 1 and computes geometric area 5 separately from signed integral 3.",
                    },
                    "note": "Triangle area geometry method receives equivalent credit.",
                },
            },
        }
        for name, data in (("en-p.json", en_paper), ("en-r.json", en_rubric), ("en-k.json", en_key)):
            (self.base / name).write_text(json.dumps(data), encoding="utf-8")
        out_dir = self.base / "en-out"
        res = subprocess.run(
            [sys.executable, str(ROOT / "scripts/print_exam.py"),
             str(self.base / "en-p.json"), str(self.base / "en-r.json"),
             "--key", str(self.base / "en-k.json"), "-o", str(out_dir)],
            cwd=self.base, capture_output=True, encoding="utf-8",
            env={**os.environ, "PYTHONUTF8": "1"},
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        p_pdf = PdfReader(out_dir / "papers/EN-v1.pdf")
        k_pdf = PdfReader(out_dir / "keys/EN-v1.pdf")
        p_txt = "".join(p.extract_text() for p in p_pdf.pages)
        k_txt = "".join(p.extract_text() for p in k_pdf.pages)
        self.assertNotRegex(p_txt, r"[\u4e00-\u9fff]")
        self.assertNotRegex(k_txt, r"[\u4e00-\u9fff]")
        self.assertIn("Student Paper", p_txt)
        self.assertIn("Student ID", p_txt)
        self.assertIn("Suggested 10 min", p_txt)
        self.assertIn("Grading Key", k_txt)
        self.assertIn("Source", k_txt)
        self.assertIn("6 pts", k_txt)
        for pg, x, y, _ in positioned_fragments(p_pdf) + positioned_fragments(k_pdf):
            self.assertGreaterEqual(x, print_exam.X - 1.0)
            self.assertLessEqual(x, print_exam.RIGHT + 1.0)

        # Explicit --lang en on Chinese paper still renders cleanly with CJK font support.
        zh_p = self.base / "zh-p.json"
        zh_p.write_text(json.dumps(self.paper, ensure_ascii=False), encoding="utf-8")
        override_out = self.base / "override-en"
        res2 = subprocess.run(
            [sys.executable, str(ROOT / "scripts/print_exam.py"),
             str(zh_p), str(EX / "A-v1.json"), "--lang", "en", "-o", str(override_out)],
            cwd=self.base, capture_output=True, encoding="utf-8",
            env={**os.environ, "PYTHONUTF8": "1"},
        )
        self.assertEqual(res2.returncode, 0, res2.stderr)
        self.assertIn("Student Paper", PdfReader(override_out / "papers/A-v1.pdf").pages[0].extract_text())

    def test_mixed_cn_en_wrapping_and_oversized_word(self):
        from scripts import print_exam

        reg, _ = print_exam.font_setup()
        sample = "这是一段测试文字用来测试英文单词function，derivative，integration看看是否会拆断。"
        lines = list(print_exam.wrap(sample, reg, 10.5, 215))
        joined_lines = "\n".join(lines)
        for word in ("function", "derivative", "integration"):
            self.assertIn(word, joined_lines)
            self.assertTrue(any(word in ln for ln in lines), f"{word} was split across lines: {lines}")
        for ln in lines:
            self.assertLessEqual(print_exam.measure_text(ln, reg, 10.5), 215.5)

        long_word = "supercalifragilisticexpialidocious1234567890abcdefghijklmnop"
        broken = list(print_exam.wrap(long_word, reg, 10.5, 100))
        self.assertGreater(len(broken), 1)
        self.assertEqual("".join(broken), long_word)
        for ln in broken:
            self.assertLessEqual(print_exam.measure_text(ln, reg, 10.5), 100.5)

    def test_super_and_subscript_width_and_chem_math_render(self):
        from reportlab.pdfbase import pdfmetrics
        from scripts import print_exam

        reg, _ = print_exam.font_setup()
        expr = "计算 x²、x³、xⁿ、H₂O、SO₄²⁻ 和 e⁻ˣ 的变化率。"
        runs = print_exam.text_runs(expr, 10.5)
        expected_w = sum(pdfmetrics.stringWidth(chunk, reg, rsize) for chunk, rsize, _ in runs)
        self.assertAlmostEqual(print_exam.measure_text(expr, reg, 10.5), expected_w, places=4)

        self.paper["questions"][0]["body"] = expr + " 其中 function，derivative，integration 均连续。"
        dest = self.run_pdf(key=False)
        pdf = PdfReader(dest / "papers/A-v1.pdf")
        text = "".join(p.extract_text() for p in pdf.pages)
        self.assertIn("H2O", text.replace(" ", ""))
        self.assertIn("SO42-", text.replace(" ", ""))
        self.assertIn("e-x", text.replace(" ", ""))
        self.assertIn("xn", text.replace(" ", ""))

    def test_unsupported_glyph_raises_actionable_error(self):
        from scripts import print_exam

        reg, _ = print_exam.font_setup()
        cmap = print_exam.font_cmap(reg)
        if cmap is None or ord("∬") in cmap:
            self.skipTest("loaded font either uses CID fallback or supports double integral glyph")
        with self.assertRaisesRegex(ValueError, "U\\+222C"):
            print_exam.normalize_for_font("计算 ∬ f(x,y) dxdy", reg)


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

    def test_score_and_mark_precision_rules(self):
        self.data["papers"][0]["questions"][0]["points"] = 0.5
        self.data["attempts"][0]["score"] = 52.25
        self.data["errors"][0]["lost"] = 1.75
        prepared = prepare(self.data)
        self.assertEqual(prepared["papers"][0]["questions"][0]["points"], 0.5)
        self.assertEqual(prepared["attempts"][0]["score"], 52.25)
        self.assertEqual(prepared["errors"][0]["lost"], 1.75)

        for field, bad_val in [
            (("attempts", 0, "score"), 52.123456),
            (("papers", 0, "questions", 0, "points"), 0.125),
            (("errors", 0, "lost"), 2.999),
        ]:
            broken = load("revision.json")
            target = broken
            for step in field[:-1]:
                target = target[step]
            target[field[-1]] = bad_val
            with self.subTest(field=field, bad_val=bad_val):
                with self.assertRaisesRegex(ValueError, "two decimal"):
                    prepare(broken)

    def test_board_html_dynamic_peak_and_stable_task_id_storage(self):
        small = {
            "course": "高等数学",
            "demo": False,
            "snapshot": "D-3 · 第 1 版",
            "topics": [{"id": "T1", "name": "极限"}],
            "papers": [{"id": "2025", "source": "2025.pdf", "complete": True,
                        "questions": [{"id": "Q1", "topic": "T1", "points": 0.5, "loc": "p.1"}]}],
            "tasks": [{"id": "P1", "name": "练习极限", "minutes": 15, "detail": "做 3 道题", "done": False}],
            "attempts": [{"id": "A-v1", "score": 18.5, "total": 20}],
            "errors": [{"id": "A-v1·Q1", "topic": "T1", "reason": "计算失误", "lost": 1.5, "fix": "复算"}],
        }
        html = build(small)
        self.assertNotIn("Math.max(1,...matrix", html)
        self.assertIn("const peak=nums.length?fmt(Math.max(...nums)):0;", html)
        self.assertIn("exam-sprint:v2:", html)
        self.assertIn("doneById", html)
        self.assertIn("mergeAndSaveTask", html)
        self.assertIn("syncTasksFromStorage", html)
        self.assertIn("exam-sprint-progress.json", html)

        with tempfile.TemporaryDirectory() as folder:
            src = Path(folder) / "rev.json"
            out = Path(folder) / "board.html"
            src.write_text(json.dumps(small, ensure_ascii=False), encoding="utf-8")
            res = subprocess.run(
                [sys.executable, str(ROOT / "scripts/revision_board.py"), str(src), "-o", str(out)],
                capture_output=True, encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1"},
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertTrue(out.is_file())
            self.assertIn('"points": 0.5', out.read_text(encoding="utf-8"))

            bad = json.loads(json.dumps(small))
            bad["attempts"][0]["score"] = 18.1234
            bad_src = Path(folder) / "bad.json"
            bad_src.write_text(json.dumps(bad, ensure_ascii=False), encoding="utf-8")
            res_bad = subprocess.run(
                [sys.executable, str(ROOT / "scripts/revision_board.py"), str(bad_src), "-o", str(Path(folder) / "bad.html")],
                capture_output=True, encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1"},
            )
            self.assertNotEqual(res_bad.returncode, 0)
            self.assertIn("two decimal", res_bad.stderr)

    def test_english_dashboard_auto_and_explicit_lang(self):
        en_data = {
            "course": "Calculus I",
            "demo": False,
            "snapshot": "D-3 · v2",
            "target": 85,
            "topics": [{"id": "T1", "name": "Chain Rule"}, {"id": "T2", "name": "Definite Integrals"}],
            "papers": [{"id": "2025", "source": "past-2025.pdf", "complete": True,
                        "questions": [{"id": "Q1", "topic": "T1", "points": 10, "loc": "p.1"}]}],
            "tasks": [{"id": "P1", "name": "Drill chain rule", "minutes": 20, "detail": "Solve 3 problems", "done": False}],
            "attempts": [{"id": "A-v1", "score": 16, "total": 20}],
            "errors": [{"id": "A-v1 · Q2b", "topic": "T2", "reason": "Concept confusion", "lost": 4, "fix": "Split interval at zeros."}],
        }
        self.assertEqual(prepare(en_data)["lang"], "en")
        html = build(en_data)
        self.assertIn('<html lang="en">', html)
        self.assertIn('"lang": "en"', html)
        self.assertIn("Past-Paper Topic Heatmap", html)

        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "en-board.html"
            res = subprocess.run(
                [sys.executable, str(ROOT / "scripts/revision_board.py"),
                 str(EX / "revision.json"), "--lang", "en", "-o", str(out)],
                capture_output=True, encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1"},
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            text = out.read_text(encoding="utf-8")
            self.assertIn('<html lang="en">', text)
            self.assertIn('"lang": "en"', text)

        bad_lang = {**en_data, "lang": "fr"}
        with self.assertRaises(ValueError):
            prepare(bad_lang)


if __name__ == "__main__":
    unittest.main()
