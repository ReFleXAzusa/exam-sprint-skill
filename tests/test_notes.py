"""Exercise the notes export path independently from exam grading."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from pypdf import PdfReader
from scripts.print_notes import browser_path, export, render

ROOT = Path(__file__).resolve().parents[1]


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

    def test_intake_table_questionnaires_blocked(self):
        cases = [
            "| 待补充信息 | 请你填写 |\n|---|---|\n| 考试日期 | ____ |\n| 目标分数 | ____ |\n| 每天可投入时间 | ____ |",
            "| 项目 | 内容 |\n|---|---|\n| 考试日期 | ____ |\n| 目标分数 | ____ |\n| 每天可投入时间 | ____ |",
            "| Item | Your Input |\n|---|---|\n| Exam Date | ____ |\n| Target Score | ____ |",
            "| 考试日期 | 目标分数 | 每天可投入时间 |\n|---|---|---|\n| ____ | ____ | ____ |",
            "| 项目 | 内容 |\n|---|---|\n| 考试日期 | ____ |",
            "能补发无穷级数这一章的讲义吗？",
            "为了制定计划，请告诉我你的考试日期。",
            "请上传第三章的课件。",
            "What is your exam date?",
            "你的考试日期是哪一天？",
            "你每天能投入多少分钟复习？",
            "请补充资料：第三章讲义。",
            "Please upload your syllabus.",
            "| 项目 | 请填写 | 示例 |\n|---|---|---|\n| 考试日期 | ____ | 6月20日 |\n| 目标分数 | ____ | 90 |",
            "| Field | Example | Your input |\n|---|---|---|\n| Exam date | June 20 | ____ |",
            "| Field | Value | Example |\n|---|---|---|\n| Target score | ____ | 85 |",
        ]
        with tempfile.TemporaryDirectory() as folder:
            draft = Path(folder) / "diagnosis.md"
            for idx, snippet in enumerate(cases):
                with self.subTest(idx=idx, snippet=snippet[:30]):
                    pdf = draft.with_name(f"diagnosis-{idx}.pdf")
                    text = "# 诊断报告\n\n第三章课件缺失。\n\n" + snippet + "\n"
                    draft.write_text(text, encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, "chat reply"):
                        export(draft, pdf)
                    self.assertFalse(pdf.exists())
                    self.assertEqual(draft.read_text(encoding="utf-8"), text)

    def test_objective_gaps_and_confirmed_tables_allowed(self):
        sample = (
            "# 诊断报告\n\n"
            "- 待补充材料：无穷级数讲义\n"
            "- 需要补充的资料：第三章例题与作业。\n\n"
            "第三章课件缺失，暂时无法完成考点覆盖分析。\n\n"
            "填入正确的导数，完成下表。\n\n"
            "请你填写下列函数的导数。\n\n"
            "| 考点 | 权重 | 状态 |\n|---|---|---|\n| T3 无穷级数 | 20% | 缺失，待补充材料 |\n\n"
            "| 参数 | 已确认值 | 备注 |\n|---|---|---|\n"
            "| 考试日期 | 2026-06-20 | — |\n"
            "| 目标分数 | 85/100 | — |\n\n"
            "| 姓名 | 学号 | 得分 |\n|---|---|---|\n| ____ | ____ | ____ |\n"
        )
        html = render(sample)
        for expected in (
            "待补充材料：无穷级数讲义",
            "第三章例题与作业",
            "第三章课件缺失",
            "填入正确的导数，完成下表。",
            "请你填写下列函数的导数。",
            "2026-06-20",
        ):
            self.assertIn(expected, html)

    def test_confirmed_values_and_teaching_examples_are_printable(self):
        text = (
            "| 参数 | 已确认值 | 示例 | 备注 |\n|---|---|---|---|\n| 考试日期 | 6 月 20 日 | — | — |\n\n"
            "| Field | Your input | Example |\n|---|---|---|\n| Derivative | ____ | 2x |\n\n"
            "填入正确的导数，完成下表。"
        )
        html = render(text)
        self.assertIn("6 月 20 日", html)
        self.assertIn("Derivative", html)

    def test_inline_quotients_next_to_unit_prices(self):
        for expr in ("1/xy", "2/ab", "1/(xy)", "3/xyz"):
            with self.subTest(expr=expr):
                body = render(f"Price $10.50/item, margin $x$. Compute ${expr}$.").split("<body>")[1]
                self.assertEqual(body.count("<math "), 2)
                self.assertEqual(body.count("$"), 1)
                self.assertIn("$10.50/item", body)
                self.assertIn("<mo>/</mo>", body)

    def test_currency_escaped_dollar_and_math_coexistence(self):
        html1 = render("成本为$100，利润为$x$。")
        self.assertIn("成本为$100，利润为<math", html1)
        self.assertIn("<mi>x</mi>", html1)
        self.assertNotIn("<mn>100</mn>", html1)

        html2 = render("已知 $f(x) = x^2$，求利润 $50 时的 $x$。")
        self.assertIn("求利润 $50 时的 <math", html2)
        self.assertNotIn("<mn>50</mn>", html2)
        self.assertEqual(html2.count("<math "), 2)

        html3 = render(r"售价 \$100，区间 $100-$200，公式 $2x + 1 = 5$。")
        self.assertIn("售价 $100，区间 $100-$200，公式 <math", html3)
        self.assertEqual(html3.count("<math "), 1)

        html4 = render("已知 $2 xy+3=5$，求 $x$。")
        self.assertEqual(html4.count("<math "), 2)
        self.assertNotIn("$2", html4)

        html5 = render("长 $2 cm$，宽 $3 cm$。")
        self.assertEqual(html5.count("<math "), 2)
        self.assertNotIn("$2", html5)
        self.assertNotIn("$3", html5)

        html6 = render("成本$100（含税），利润为$x$。")
        self.assertIn("成本$100（含税），利润为<math", html6)
        self.assertEqual(html6.count("<math "), 1)
        self.assertNotIn("x$", html6)

        html7 = render("折后 $10.50/件，利润为$x$。")
        self.assertIn("折后 $10.50/件，利润为<math", html7)
        self.assertEqual(html7.count("<math "), 1)
        self.assertNotIn("x$", html7)

    def test_advanced_latex_commands_preserved(self):
        sample = (
            r"行内：$\boxed{x}$、$\cancel{x}$、$\xrightarrow{n}$、$A \implies B$。"
            "\n\n$$\n\\begin{cases} x & x \\ge 0 \\\\ -x & x < 0 \\end{cases}\n$$\n\n"
            "$$\n\\begin{align*} a &= b + c \\\\ d &= e + f \\end{align*}\n$$\n"
        )
        html = render(sample)
        self.assertEqual(html.count("<math "), 6)
        self.assertIn('menclose notation="box"', html)
        self.assertIn('menclose notation="updiagonalstrike"', html)
        self.assertIn('menclose[notation~="box"]', html)
        self.assertIn('menclose[notation~="updiagonalstrike"]', html)

    def test_unsupported_latex_reports_specific_command(self):
        with self.assertRaisesRegex(ValueError, r"\\nonexistentcmd"):
            render(r"测试公式：$\nonexistentcmd{x}$")

    def test_cli_help_without_optional_dependencies(self):
        with tempfile.TemporaryDirectory() as folder:
            blocker = Path(folder) / "sitecustomize.py"
            blocker.write_text(
                "import sys\n"
                "class _Block:\n"
                "    def find_spec(self, name, path=None, target=None):\n"
                "        if name.split('.')[0] in {'mistune', 'pypdf', 'latex2mathml'}:\n"
                "            raise ModuleNotFoundError(f'blocked {name}')\n"
                "sys.meta_path.insert(0, _Block())\n",
                encoding="utf-8",
            )
            env = {**os.environ, "PYTHONPATH": folder, "PYTHONUTF8": "1"}
            res = subprocess.run(
                [sys.executable, str(ROOT / "scripts/print_notes.py"), "--help"],
                capture_output=True, encoding="utf-8", env=env,
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("usage:", res.stdout.lower())

            draft = Path(folder) / "sample.md"
            draft.write_text("# Test\n\nBody", encoding="utf-8")
            res_run = subprocess.run(
                [sys.executable, str(ROOT / "scripts/print_notes.py"), str(draft), "-o", str(Path(folder) / "out.pdf")],
                capture_output=True, encoding="utf-8", env=env,
            )
            self.assertNotEqual(res_run.returncode, 0)
            self.assertNotIn("Traceback", res_run.stderr)
            self.assertIn("requirements.txt", res_run.stderr)

    def test_english_intake_parity_and_lang_attr(self):
        blocked = [
            "| Exam Date | Target Score | Daily Study Time |\n|---|---|---|\n| ____ | ____ | ____ |",
            "| Item | Value |\n|---|---|\n| Exam Date | ____ |",
            "When is your exam?",
            "How many minutes can you study each evening?",
            "Could you upload the Chapter 3 slides?",
            "Reply example: 60 min/day, integrals weakest.",
        ]
        for snippet in blocked:
            with self.subTest(blocked=snippet[:35]):
                with self.assertRaisesRegex(ValueError, "chat reply"):
                    render("# Diagnosis\n\nChapter 3 is missing.\n\n" + snippet)

        allowed = (
            "# Calculus I Diagnostic Report\n\n"
            "- Missing material: Chapter 3 infinite series notes.\n"
            "- Materials needed: Chapter 3 worked examples.\n\n"
            "Fill in the missing derivatives in the table below.\n\n"
            "| Parameter | Confirmed | Notes |\n|---|---|---|\n"
            "| Exam Date | 2026-06-20 | — |\n"
            "| Target Score | 85/100 | — |\n\n"
            "| Name | Student ID | Score |\n|---|---|---|\n| ____ | ____ | ____ |\n"
        )
        html = render(allowed)
        self.assertIn('<html lang="en">', html)
        self.assertIn("Missing material: Chapter 3 infinite series notes.", html)
        self.assertIn("Fill in the missing derivatives in the table below.", html)
