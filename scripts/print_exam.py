#!/usr/bin/env python3
"""Typeset a student paper and an optional, independent grading key on A4."""
from __future__ import annotations

import argparse
import io
import os
import re
import sys
from decimal import Decimal
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfbase.ttfonts import TTFont, TTFError
from reportlab.pdfgen.canvas import Canvas

if __package__:
    from .check_scores import read, reconcile, check
else:
    from check_scores import read, reconcile, check

W, H = A4
X, RIGHT, BOTTOM = 44, W - 44, 56
INK, MUTED, RULE = "#192f37", "#536873", "#d2dddf"


def font_setup(font=None):
    normal = [font] if font else [
        "C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/Deng.ttf",
        "/System/Library/Fonts/STHeiti Light.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"]
    for path in normal:
        if Path(path).is_file():
            pdfmetrics.registerFont(TTFont("ExamText", str(path)))
            bold = Path(path).with_name("msyhbd.ttc")
            if not font and bold.is_file():
                pdfmetrics.registerFont(TTFont("ExamBold", str(bold)))
                return "ExamText", "ExamBold"
            return "ExamText", "ExamText"
    if font:
        raise ValueError("font file not found")
    print("warning: CID fallback requires a CJK-capable PDF reader. Prefer --font.", file=sys.stderr)
    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    return "STSong-Light", "STSong-Light"


def positive(value):
    return isinstance(value, Decimal) and value.is_finite() and 0 < value <= 10000 and value == int(value)


def string(obj, field):
    value = obj[field]
    check(isinstance(value, str) and bool(value.strip()), f"missing text: {field}")
    return value


def validate(paper, rubric, key):
    code = string(paper, "exam")
    check(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,31}", code), "unsafe exam ID")
    check(set(paper) == {"exam", "title", "minutes", "instructions", "questions"}, "unexpected paper fields")
    string(paper, "title")
    string(paper, "instructions")
    check(positive(paper["minutes"]), "invalid duration")
    questions = rubric["questions"]
    caps = {p: v for q in questions.values() for p, v in q["points"].items()}
    reconcile(rubric, {"exam": code, "attempt": "layout", "awards": caps})
    ids = [q["id"] for q in paper["questions"]]
    check(len(set(ids)) == len(ids) and set(ids) == set(questions), "question IDs differ")
    if key is not None:
        check(key["exam"] == code and set(key["solutions"]) == set(ids), "wrong key")
    for q in paper["questions"]:
        qid = q["id"]
        check(set(q) == {"id", "title", "body", "minutes", "lines"}, f"{qid}: unexpected fields")
        check(positive(q["minutes"]) and positive(q["lines"]) and q["lines"] <= 100, "invalid time/lines")
        string(q, "title")
        string(q, "body")
        if key is not None:
            solution = key["solutions"][qid]
            for field in ("source", "steps", "note"):
                string(solution, field)
            check(set(solution["criteria"]) == set(questions[qid]["points"]), f"{qid}: criteria differ")
            for point in solution["criteria"]:
                string(solution["criteria"], point)
    check(sum(q["minutes"] for q in paper["questions"]) == paper["minutes"], "minutes differ")


def wrap(text, font, size, width):
    for paragraph in text.split("\n"):
        line = ""
        for chunk in re.findall(r"[a-zA-Z0-9_.%-]+|.", paragraph):
            if pdfmetrics.stringWidth(chunk, font, size) > width:
                chunks = list(chunk)
            else:
                chunks = [chunk]
            for word in chunks:
                if pdfmetrics.stringWidth(line + word, font, size) > width:
                    carry = ""
                    if word in "，。！？；、：）】”" and len(line) > 2:
                        carry, line = line[-2:], line[:-2]
                    yield line.rstrip()
                    line = carry
                if line or word.strip():
                    line += word
        yield line.rstrip()


class Booklet:
    def __init__(self, paper, rubric, fonts, key=None):
        self.reg, self.bold = fonts
        self.paper, self.rubric, self.key = paper, rubric, key
        self.accent = "#8d4827" if key else "#00665e"
        self.pale = "#faf0e9" if key else "#edf6f3"
        self.label = "评分参考" if key else "学生试卷"
        self.stream = io.BytesIO()
        self.c = Canvas(self.stream, pagesize=A4, pageCompression=1)
        self.c.setAuthor("Exam Sprint")
        self.c.setTitle(f"{paper['title']} · {self.label} · {paper['exam']}")
        self.page = 0
        self.current = ""

    def text(self, x, y, value, size=10, color=INK, font=None, right=False, width=None):
        face = font or self.reg
        if width and pdfmetrics.stringWidth(value, face, size) > width:
            raise ValueError(f"shorten label: {value}")
        self.c.setFillColor(HexColor(color))
        self.c.setFont(face, size)
        if re.search("[₀-₉⁰¹²³⁴-⁹]", value):
            if right:
                x -= pdfmetrics.stringWidth(value, face, size)
            for part in re.split("([₀-₉⁰¹²³⁴-⁹])", value):
                script = "₀₁₂₃₄₅₆₇₈₉⁰¹²³⁴⁵⁶⁷⁸⁹".find(part) if len(part)==1 else -1
                dy, scale = (0, 1) if script < 0 else (-.23 if script < 10 else .36, .72)
                chunk = str(script % 10) if script >= 0 else part
                self.c.setFont(face, size*scale)
                self.c.drawString(x, y+size*dy, chunk)
                x += pdfmetrics.stringWidth(chunk, face, size*scale)
        else:
            (self.c.drawRightString if right else self.c.drawString)(x, y, value)

    def rule(self, y, color=RULE):
        self.c.setStrokeColor(HexColor(color))
        self.c.setLineWidth(.55)
        self.c.line(X, y, RIGHT, y)

    def tint(self, y, height):
        self.c.setFillColor(HexColor(self.pale))
        self.c.roundRect(X, y-height, RIGHT-X, height, 4, stroke=0, fill=1)

    def new_page(self, continuation=False):
        if self.page:
            self.c.showPage()
        self.page += 1
        self.c.setFillColor(HexColor(self.accent))
        for i in range(3):
            self.c.rect(X + 5*i, H-46, 3, 6+3*i, stroke=0, fill=1)
        self.text(X+21, H-46, "EXAM SPRINT", 10, self.accent, "Helvetica-Bold")
        self.text(RIGHT, H-46, self.label+"    /    "+self.paper["exam"], 10, self.accent,
                  self.bold, True, 320)
        self.rule(H-56, self.accent)
        self.rule(43)
        self.text(X, 27, self.paper["title"]+"    /    "+self.label, 8.5, MUTED, width=400)
        self.text(RIGHT, 27, f"{self.page:02}", 10, self.accent, "Helvetica-Bold", True)
        self.y = H-78
        if continuation:
            self.text(X, self.y, self.current+"   /   续", 10, self.accent, self.bold, width=450)
            self.y -= 23

    def ensure(self, height):
        if self.y - height < BOTTOM:
            self.new_page(True)

    def paragraph(self, value, size=10.5, leading=18, color=INK):
        for line in wrap(value, self.reg, size, RIGHT-X):
            self.ensure(leading)
            self.text(X, self.y, line, size, color)
            self.y -= leading

    def heading(self):
        self.new_page()
        self.y -= 12
        self.text(X, self.y, self.paper["title"], 21, INK, self.bold, width=333)
        self.text(RIGHT, self.y+1, f"{self.paper['minutes']} 分钟    /    {self.rubric['total']} 分",
                  11, self.accent, self.bold, True, 160)
        self.y -= 28
        if not self.key:
            self.text(X, self.y, "姓名   ____________________          学号   ____________________          得分   __________", 10, MUTED)
            self.y -= 24
            self.paragraph(self.paper["instructions"], 9.5, 16, MUTED)
        else:
            self.paragraph("按评分点逐项核对。等价过程可得分，同一错误按下列规则处理。", 10, 16, MUTED)
        self.y -= 4

    def question(self, q):
        qid = q["id"]
        spec = self.rubric["questions"][qid]
        self.current = qid
        if self.key:
            s = self.key["solutions"][qid]
            count = lambda v, size, width: len(list(wrap(v, self.reg, size, width)))
            height = (56 + count(s["steps"], 10.5, RIGHT-X)*18 + count(s["source"], 9, RIGHT-X)*15
                      + count(s["note"], 9, RIGHT-X)*15
                      + sum(9+14*count(t, 9.5, RIGHT-X-95) for t in s["criteria"].values()))
        else:
            height = 50 + len(list(wrap(q["body"], self.reg, 10.5, RIGHT-X)))*18 + int(q["lines"])*21
        if self.y - min(height, H-78-BOTTOM) < BOTTOM and self.y < H-78:
            if self.y-BOTTOM < 97 or height <= H-78-BOTTOM:
                self.new_page()
        self.tint(self.y+9, 28)
        self.text(X+10, self.y-10, qid+"    "+q["title"], 12, self.accent, self.bold, width=330)
        tag = f"{spec['max']} 分" if self.key else f"建议 {q['minutes']} 分钟    /    {spec['max']} 分"
        self.text(RIGHT-10, self.y-9, tag, 9.5, self.accent, self.bold, True, 145)
        self.y -= 39
        if not self.key:
            self.paragraph(q["body"])
            for _ in range(int(q["lines"])):
                self.ensure(21)
                self.rule(self.y-11)
                self.y -= 21
        else:
            self.paragraph(s["steps"])
            self.paragraph("依据    "+s["source"], 9, 15, MUTED)
            self.y -= 5
            for pid, cap in spec["points"].items():
                lines = list(wrap(s["criteria"][pid], self.reg, 9.5, RIGHT-X-95))
                self.ensure(min(9+14*len(lines), 600))
                self.text(X, self.y, pid, 9, self.accent, self.bold, width=50)
                self.text(RIGHT, self.y, f"{cap} 分", 9, INK, self.bold, True, 39)
                for line in lines:
                    self.ensure(14)
                    self.text(X+53, self.y, line, 9.5)
                    self.y -= 14
                self.rule(self.y+5)
                self.y -= 9
            self.paragraph(s["note"], 9, 15, MUTED)
        self.y -= 14

    def render(self):
        self.heading()
        for question in self.paper["questions"]:
            self.question(question)
        self.c.save()
        return self.stream.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paper", type=Path)
    parser.add_argument("rubric", type=Path)
    parser.add_argument("--key", type=Path, help="private solution JSON, omit for paper only")
    parser.add_argument("--font", help="TrueType font with required glyphs")
    parser.add_argument("-o", "--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        paper, rubric = read(args.paper), read(args.rubric)
        key = read(args.key) if args.key else None
        validate(paper, rubric, key)
        fonts = font_setup(args.font or os.environ.get("EXAM_SPRINT_FONT"))
        name = paper["exam"] + ".pdf"
        files = {args.out / "papers" / name: Booklet(paper, rubric, fonts).render()}
        if key is not None:
            files[args.out / "keys" / name] = Booklet(paper, rubric, fonts, key).render()
        for path in files:
            check(not path.exists(), f"{path} exists, choose a new output folder")
        for path, data in files.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(data)
            print(path)
    except (ValueError, OSError, ArithmeticError, KeyError, TypeError, AttributeError, TTFError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
