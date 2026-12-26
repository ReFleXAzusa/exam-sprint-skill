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

if __package__:
    from .check_scores import read, reconcile, check
else:
    from check_scores import read, reconcile, check

W, H = 595.2755905511812, 841.8897637795276
X, RIGHT, BOTTOM = 44, W - 44, 56
CONTENT_W = RIGHT - X
INK, MUTED, RULE = "#192f37", "#536873", "#d2dddf"


def _reportlab():
    try:
        from reportlab.lib.colors import HexColor
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.cidfonts import UnicodeCIDFont
        from reportlab.pdfbase.ttfonts import TTFont, TTFError
        from reportlab.pdfgen.canvas import Canvas
    except ImportError as exc:
        raise ImportError(
            'Missing optional dependency \'reportlab\'. Run: python -m pip install "reportlab>=4,<6"'
        ) from exc
    return HexColor, A4, pdfmetrics, UnicodeCIDFont, TTFont, TTFError, Canvas

# Platform-matched (regular, bold) font families so regular and bold never mix unrelated typefaces.
FONT_FAMILIES = [
    # Windows (CJK + Unicode)
    ("C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/msyhbd.ttc"),
    ("C:/Windows/Fonts/Deng.ttf", "C:/Windows/Fonts/Dengb.ttf"),
    ("C:/Windows/Fonts/simhei.ttf", None),
    # macOS (CJK + Unicode)
    ("/System/Library/Fonts/PingFang.ttc", None),
    ("/System/Library/Fonts/Hiragino Sans GB.ttc", None),
    ("/System/Library/Fonts/STHeiti Light.ttc", "/System/Library/Fonts/STHeiti Medium.ttc"),
    # Linux (CJK + Unicode)
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"),
    ("/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc", "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc"),
    ("/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc", "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc"),
    ("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", None),
    ("/usr/share/fonts/truetype/wqy/wqy-microhei.ttc", None),
]

LATIN_FONT_FAMILIES = [
    ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/segoeuib.ttf"),
    ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
    ("/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"),
]

_CJK_RE = re.compile(r"[\u4e00-\u9fff]")

EXAM_I18N = {
    "zh": {
        "paper_label": "学生试卷",
        "key_label": "评分参考",
        "meta_fmt": "{minutes} 分钟    /    {total} 分",
        "student_line": "姓名   ____________________          学号   ____________________          得分   __________",
        "key_intro": "按评分点逐项核对。等价过程可得分，同一错误按下列规则处理。",
        "q_key_tag": "{max} 分",
        "q_paper_tag": "建议 {minutes} 分钟    /    {max} 分",
        "source_prefix": "依据    ",
        "point_score": "{cap} 分",
        "cont_suffix": "   /   续",
    },
    "en": {
        "paper_label": "Student Paper",
        "key_label": "Grading Key",
        "meta_fmt": "{minutes} min    /    {total} pts",
        "student_line": "Name   ____________________          Student ID   ____________________          Score   __________",
        "key_intro": "Grade point by point. Award credit for equivalent valid methods and apply follow-through rules consistently.",
        "q_key_tag": "{max} pts",
        "q_paper_tag": "Suggested {minutes} min    /    {max} pts",
        "source_prefix": "Source    ",
        "point_score": "{cap} pts",
        "cont_suffix": "   /   cont.",
    },
}


def _en_pts(value) -> str:
    return f"{value} pt" if value == 1 else f"{value} pts"


def contains_cjk(paper: dict, key: dict | None = None) -> bool:
    """Choose glyph coverage from the content independently of UI language."""
    samples = [paper.get("title", ""), paper.get("instructions", "")]
    for q in paper.get("questions", []):
        samples.extend([q.get("id", ""), q.get("title", ""), q.get("body", "")])
    if key is not None:
        for sol in key.get("solutions", {}).values():
            samples.extend([sol.get("source", ""), sol.get("steps", ""), sol.get("note", "")])
            samples.extend(sol.get("criteria", {}).keys())
            samples.extend(sol.get("criteria", {}).values())
    return any(_CJK_RE.search(str(s)) for s in samples)


def resolve_lang(paper: dict, key: dict | None = None, explicit: str | None = None) -> str:
    lang = explicit if explicit is not None else paper.get("lang")
    if lang is not None:
        check(lang in EXAM_I18N, "lang must be 'zh' or 'en'")
        return lang
    return "zh" if contains_cjk(paper, key) else "en"

SUBSCRIPTS = {
    "₀": "0", "₁": "1", "₂": "2", "₃": "3", "₄": "4",
    "₅": "5", "₆": "6", "₇": "7", "₈": "8", "₉": "9",
    "₊": "+", "₋": "-", "₌": "=", "₍": "(", "₎": ")",
    "ₐ": "a", "ₑ": "e", "ₕ": "h", "ᵢ": "i", "ⱼ": "j",
    "ₖ": "k", "ₗ": "l", "ₘ": "m", "ₙ": "n", "ₒ": "o",
    "ₚ": "p", "ᵣ": "r", "ₛ": "s", "ₜ": "t", "ᵤ": "u",
    "ᵥ": "v", "ₓ": "x",
}

SUPERSCRIPTS = {
    "⁰": "0", "¹": "1", "²": "2", "³": "3", "⁴": "4",
    "⁵": "5", "⁶": "6", "⁷": "7", "⁸": "8", "⁹": "9",
    "⁺": "+", "⁻": "-", "⁼": "=", "⁽": "(", "⁾": ")",
    "ᵃ": "a", "ᵇ": "b", "ᶜ": "c", "ᵈ": "d", "ᵉ": "e",
    "ᶠ": "f", "ᵍ": "g", "ʰ": "h", "ⁱ": "i", "ʲ": "j",
    "ᵏ": "k", "ˡ": "l", "ᵐ": "m", "ⁿ": "n", "ᵒ": "o",
    "ᵖ": "p", "ʳ": "r", "ˢ": "s", "ᵗ": "t", "ᵘ": "u",
    "ᵛ": "v", "ʷ": "w", "ˣ": "x", "ʸ": "y", "ᶻ": "z",
    "ᵀ": "T",
}

SCRIPT_CHARS = "".join(SUBSCRIPTS) + "".join(SUPERSCRIPTS)
SCRIPT_RE = re.compile(f"([{re.escape(SCRIPT_CHARS)}])")
TOKEN_RE = re.compile(
    rf"[A-Za-z0-9]+(?:[._%'\-][A-Za-z0-9]+)*[{re.escape(SCRIPT_CHARS)}]*|"
    rf"[A-Za-z0-9_.%-]+|"
    rf"[{re.escape(SCRIPT_CHARS)}]+|"
    r"."
)

# Safe typography fallbacks used ONLY when the loaded TrueType font lacks a glyph.
GLYPH_FALLBACKS = {
    "−": "-",
    "–": "-",
    "—": "--",
    "′": "'",
    "″": "''",
    "⋅": "·",
    "⇒": "=>",
    "⇐": "<=",
    "⇔": "<=>",
    "→": "->",
    "←": "<-",
    "↔": "<->",
}

NO_LINE_START = set("，。！？；、：）】》』”’,.!?;:)]}%°′″")
NO_LINE_END = set("（【《『“‘([{")


def font_setup(font=None, *, lang: str = "zh"):
    _, _, pdfmetrics, UnicodeCIDFont, TTFont, TTFError, _ = _reportlab()
    if font:
        path = Path(font)
        if not path.is_file():
            raise ValueError(f"font file not found: {font}")
        pdfmetrics.registerFont(TTFont("ExamText", str(path)))
        return "ExamText", "ExamText"

    families = (LATIN_FONT_FAMILIES + FONT_FAMILIES) if lang == "en" else FONT_FAMILIES
    for reg_path, bold_path in families:
        if not Path(reg_path).is_file():
            continue
        try:
            pdfmetrics.registerFont(TTFont("ExamText", reg_path))
        except TTFError:
            continue
        if bold_path and Path(bold_path).is_file():
            try:
                pdfmetrics.registerFont(TTFont("ExamBold", bold_path))
                return "ExamText", "ExamBold"
            except TTFError:
                pass
        return "ExamText", "ExamText"

    if lang == "en":
        return "Helvetica", "Helvetica-Bold"
    print("warning: CID fallback requires a CJK-capable PDF reader. Prefer --font.", file=sys.stderr)
    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    return "STSong-Light", "STSong-Light"


def font_cmap(face: str) -> dict[int, int] | None:
    _, _, pdfmetrics, _, _, _, _ = _reportlab()
    font_obj = pdfmetrics.getFont(face)
    tt_face = getattr(font_obj, "face", None)
    return getattr(tt_face, "charToGlyph", None)


def normalize_for_font(value: str, face: str) -> str:
    """Resolve missing glyphs via unambiguous fallbacks or raise an actionable error."""
    cmap = font_cmap(face)
    if cmap is None:
        return value
    out = []
    missing = []
    for ch in value:
        if ch in "\n\r\t " or ch in SUBSCRIPTS or ch in SUPERSCRIPTS or ord(ch) in cmap:
            out.append(ch)
            continue
        fallback = GLYPH_FALLBACKS.get(ch)
        if fallback and all(ord(c) in cmap for c in fallback):
            out.append(fallback)
        else:
            missing.append(ch)
    if missing:
        unique = list(dict.fromkeys(missing))
        sample = ", ".join(f"'{c}' (U+{ord(c):04X})" for c in unique[:6])
        raise ValueError(
            f"Current font lacks glyph(s) {sample}. "
            "Pass --font with a font supporting these symbols, or use print_notes.py for complex LaTeX formulas."
        )
    return "".join(out)


def text_runs(value: str, size: float) -> list[tuple[str, float, float]]:
    """Split text into (chunk, run_size, dy) runs so measurement and drawing are identical."""
    if not SCRIPT_RE.search(value):
        return [(value, size, 0.0)]
    runs: list[tuple[str, float, float]] = []
    for part in SCRIPT_RE.split(value):
        if not part:
            continue
        if len(part) == 1 and part in SUBSCRIPTS:
            chunk, rsize, dy = SUBSCRIPTS[part], size * 0.72, -0.23 * size
        elif len(part) == 1 and part in SUPERSCRIPTS:
            chunk, rsize, dy = SUPERSCRIPTS[part], size * 0.72, 0.36 * size
        else:
            chunk, rsize, dy = part, size, 0.0
        if runs and runs[-1][1] == rsize and runs[-1][2] == dy:
            prev_text, prev_size, prev_dy = runs[-1]
            runs[-1] = (prev_text + chunk, prev_size, prev_dy)
        else:
            runs.append((chunk, rsize, dy))
    return runs


def measure_text(value: str, face: str, size: float) -> float:
    _, _, pdfmetrics, _, _, _, _ = _reportlab()
    return sum(pdfmetrics.stringWidth(chunk, face, rsize) for chunk, rsize, _ in text_runs(value, size))


def positive(value):
    return isinstance(value, Decimal) and value.is_finite() and 0 < value <= 10000 and value == int(value)


def string(obj, field):
    value = obj[field]
    check(isinstance(value, str) and bool(value.strip()), f"missing text: {field}")
    return value


def validate(paper, rubric, key):
    code = string(paper, "exam")
    check(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,31}", code), "unsafe exam ID")
    required = {"exam", "title", "minutes", "instructions", "questions"}
    allowed = required | {"lang"}
    check(required.issubset(paper) and set(paper).issubset(allowed), "unexpected paper fields")
    if "lang" in paper:
        check(paper["lang"] in EXAM_I18N, "lang must be 'zh' or 'en'")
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


def _split_oversized_token(token: str, font: str, size: float, width: float) -> list[str]:
    pieces: list[str] = []
    remaining = token
    while remaining and measure_text(remaining, font, size) > width:
        cut = 0
        preferred = 0
        for idx in range(1, len(remaining) + 1):
            if measure_text(remaining[:idx], font, size) > width:
                break
            cut = idx
            if remaining[idx - 1] in "-_/":
                preferred = idx
        split_at = preferred if preferred >= max(2, cut // 2) else max(1, cut)
        pieces.append(remaining[:split_at])
        remaining = remaining[split_at:]
    if remaining:
        pieces.append(remaining)
    return pieces


def wrap(text: str, font: str, size: float, width: float):
    """Wrap mixed CN/EN text while keeping ASCII words intact and respecting kinsoku rules."""
    if width <= 0:
        raise ValueError("layout width must be positive")
    for paragraph in text.split("\n"):
        if not paragraph:
            yield ""
            continue
        raw_tokens = TOKEN_RE.findall(paragraph)
        tokens: list[str] = []
        for tok in raw_tokens:
            if measure_text(tok, font, size) > width:
                tokens.extend(_split_oversized_token(tok, font, size, width))
            else:
                tokens.append(tok)

        line_tokens: list[str] = []
        line_text = ""

        for tok in tokens:
            if not line_tokens and not tok.strip():
                continue
            candidate = line_text + tok
            if line_tokens and measure_text(candidate, font, size) > width:
                carry: list[str] = []
                if tok in NO_LINE_START:
                    # Keep punctuation attached to its preceding token without splitting an English word.
                    trimmed = list(line_tokens)
                    while trimmed and not trimmed[-1].strip():
                        trimmed.pop()
                    if len(trimmed) > 1:
                        last = trimmed[-1]
                        if measure_text(last + tok, font, size) <= width:
                            carry = [trimmed.pop()]
                            line_tokens = trimmed
                elif len(line_tokens) > 1 and line_tokens[-1] in NO_LINE_END:
                    carry = [line_tokens.pop()]

                yield "".join(line_tokens).rstrip()
                line_tokens = carry
                line_text = "".join(line_tokens)
                if not line_tokens and not tok.strip():
                    continue
                if line_tokens and measure_text(line_text + tok, font, size) > width:
                    yield line_text.rstrip()
                    line_tokens = []
                    line_text = ""

            line_tokens.append(tok)
            line_text += tok

        yield "".join(line_tokens).rstrip()


def _fit_size(value: str, face: str, sizes: tuple[float, ...], max_width: float) -> float | None:
    for size in sizes:
        if measure_text(value, face, size) <= max_width:
            return size
    return None


class Booklet:
    def __init__(self, paper, rubric, fonts, key=None, lang=None):
        HexColor, A4, pdfmetrics, _, _, _, Canvas = _reportlab()
        self._HexColor = HexColor
        self._pdfmetrics = pdfmetrics
        self.reg, self.bold = fonts
        self.paper, self.rubric, self.key = paper, rubric, key
        self.lang = resolve_lang(paper, key, lang)
        self.t = EXAM_I18N[self.lang]
        self.accent = "#8d4827" if key else "#00665e"
        self.pale = "#faf0e9" if key else "#edf6f3"
        self.label = self.t["key_label"] if key else self.t["paper_label"]
        self.stream = io.BytesIO()
        self.c = Canvas(self.stream, pagesize=A4, pageCompression=1)
        self.c.setAuthor("Exam Sprint")
        self.c.setTitle(f"{paper['title']} · {self.label} · {paper['exam']}")
        self.page = 0
        self.current = ""

    def _clean(self, value: str, face: str) -> str:
        return normalize_for_font(value, face)

    def _measure(self, value: str, face: str, size: float) -> float:
        return measure_text(self._clean(value, face), face, size)

    def _wrap(self, value: str, face: str, size: float, width: float) -> list[str]:
        return list(wrap(self._clean(value, face), face, size, width))

    def text(self, x, y, value, size=10, color=INK, font=None, right=False, width=None):
        face = font or self.reg
        clean = self._clean(value, face)
        measured = measure_text(clean, face, size)
        if width and measured > width + 0.5:
            raise ValueError(
                f"Cannot fit {self.label} text in {width:.0f}pt: {clean!r}. "
                "Shorten this label or switch to print_notes.py."
            )
        self.c.setFillColor(self._HexColor(color))
        runs = text_runs(clean, size)
        if len(runs) == 1 and runs[0][2] == 0.0:
            self.c.setFont(face, size)
            (self.c.drawRightString if right else self.c.drawString)(x, y, clean)
            return
        cursor = x - measured if right else x
        for chunk, rsize, dy in runs:
            self.c.setFont(face, rsize)
            self.c.drawString(cursor, y + dy, chunk)
            cursor += self._pdfmetrics.stringWidth(chunk, face, rsize)

    def rule(self, y, color=RULE):
        self.c.setStrokeColor(self._HexColor(color))
        self.c.setLineWidth(.55)
        self.c.line(X, y, RIGHT, y)

    def tint(self, y, height):
        self.c.setFillColor(self._HexColor(self.pale))
        self.c.roundRect(X, y - height, CONTENT_W, height, 4, stroke=0, fill=1)

    def new_page(self, continuation=False):
        if self.page:
            self.c.showPage()
        self.page += 1
        self.c.setFillColor(self._HexColor(self.accent))
        for i in range(3):
            self.c.rect(X + 5 * i, H - 46, 3, 6 + 3 * i, stroke=0, fill=1)
        self.text(X + 21, H - 46, "EXAM SPRINT", 10, self.accent, "Helvetica-Bold")
        header_right = self.label + "    /    " + self.paper["exam"]
        hr_size = _fit_size(self._clean(header_right, self.bold), self.bold, (10, 9, 8), 360)
        if hr_size is None:
            raise ValueError(f"Exam header too wide to fit on A4: {header_right!r}")
        self.text(RIGHT, H - 46, header_right, hr_size, self.accent, self.bold, True)
        self.rule(H - 56, self.accent)
        self.rule(43)

        footer_max_w = CONTENT_W - 44
        footer_full = self.paper["title"] + "    /    " + self.label
        footer_size = _fit_size(self._clean(footer_full, self.reg), self.reg, (8.5, 7.5, 7.0), footer_max_w)
        if footer_size is not None:
            self.text(X, 27, footer_full, footer_size, MUTED)
        else:
            footer_lines = self._wrap(footer_full, self.reg, 7.0, footer_max_w)
            if len(footer_lines) <= 2:
                self.text(X, 32, footer_lines[0], 7.0, MUTED)
                self.text(X, 22, footer_lines[1], 7.0, MUTED)
            else:
                self.text(X, 27, self.paper["exam"] + "    /    " + self.label, 8.5, MUTED)

        self.text(RIGHT, 27, f"{self.page:02}", 10, self.accent, "Helvetica-Bold", True)
        self.y = H - 78
        if continuation:
            cont_lines = self._wrap(self.current + self.t["cont_suffix"], self.bold, 10, CONTENT_W)
            for line in cont_lines:
                self.text(X, self.y, line, 10, self.accent, self.bold)
                self.y -= 15
            self.y -= 8

    def ensure(self, height):
        if self.y - height < BOTTOM:
            self.new_page(True)

    def paragraph(self, value, size=10.5, leading=18, color=INK):
        for line in self._wrap(value, self.reg, size, CONTENT_W):
            self.ensure(leading)
            self.text(X, self.y, line, size, color)
            self.y -= leading

    def heading(self):
        self.new_page()
        self.y -= 12
        meta = self.t["meta_fmt"].format(minutes=self.paper["minutes"], total=self.rubric["total"])
        meta_size = _fit_size(self._clean(meta, self.bold), self.bold, (11, 10, 9), 185)
        if meta_size is None:
            raise ValueError(f"Duration/total label too wide for A4 header: {meta!r}")
        meta_w = self._measure(meta, self.bold, meta_size)
        title_w = CONTENT_W - meta_w - 16
        if title_w < 180:
            raise ValueError(f"Insufficient title width after duration/total badge: {meta!r}")

        title = self.paper["title"]
        single_size = _fit_size(self._clean(title, self.bold), self.bold, (21, 18, 16), title_w)
        if single_size is not None:
            self.text(X, self.y, title, single_size, INK, self.bold)
            self.text(RIGHT, self.y + 1, meta, meta_size, self.accent, self.bold, True)
            self.y -= max(28, single_size + 7)
        else:
            title_size, leading = 16.0, 22.0
            title_lines = self._wrap(title, self.bold, title_size, title_w)
            if len(title_lines) > 3:
                title_size, leading = 14.5, 20.0
                title_lines = self._wrap(title, self.bold, title_size, title_w)
            if len(title_lines) > 5:
                raise ValueError(
                    f"Paper title requires {len(title_lines)} lines and exceeds header budget; "
                    "please shorten the title."
                )
            self.text(RIGHT, self.y + 1, meta, meta_size, self.accent, self.bold, True)
            for line in title_lines:
                self.text(X, self.y, line, title_size, INK, self.bold)
                self.y -= leading
            self.y -= 6

        if not self.key:
            self.text(X, self.y, self.t["student_line"], 10, MUTED)
            self.y -= 24
            self.paragraph(self.paper["instructions"], 9.5, 16, MUTED)
        else:
            self.paragraph(self.t["key_intro"], 10, 16, MUTED)
        self.y -= 4

    def _prepare_question_banner(self, q, spec):
        qid = q["id"]
        tag = (self.t["q_key_tag"].format(max=spec["max"]) if self.key
               else self.t["q_paper_tag"].format(minutes=q["minutes"], max=spec["max"]))
        tag_size = _fit_size(self._clean(tag, self.bold), self.bold, (9.5, 9.0, 8.5), 185)
        if tag_size is None:
            raise ValueError(f"{qid}: score/time badge too wide: {tag!r}")
        tag_w = self._measure(tag, self.bold, tag_size)
        title_w = CONTENT_W - 20 - tag_w - 14
        if title_w < 140:
            raise ValueError(f"{qid}: insufficient width for question title alongside {tag!r}")

        heading_text = qid + "    " + q["title"]
        title_size, title_leading = 12.0, 16.5
        title_lines = self._wrap(heading_text, self.bold, title_size, title_w)
        if len(title_lines) > 2:
            title_size, title_leading = 11.0, 15.5
            title_lines = self._wrap(heading_text, self.bold, title_size, title_w)
        if len(title_lines) > 6:
            raise ValueError(f"{qid}: question title requires {len(title_lines)} lines; shorten the title.")
        banner_h = max(28.0, 12.0 + len(title_lines) * title_leading)
        return title_lines, title_size, title_leading, tag, tag_size, banner_h

    def _prepare_criteria_layout(self, qid: str, spec: dict, criteria: dict):
        score_texts = {
            pid: (_en_pts(cap) if self.lang == "en" else self.t["point_score"].format(cap=cap))
            for pid, cap in spec["points"].items()
        }
        score_size = 9.0
        max_score_w = max(self._measure(txt, self.bold, score_size) for txt in score_texts.values())
        if max_score_w > 82:
            score_size = 8.5
            max_score_w = max(self._measure(txt, self.bold, score_size) for txt in score_texts.values())
        score_col_w = max(39.0, max_score_w + 6.0)

        pid_size = 9.0
        max_pid_w = max(self._measure(pid, self.bold, pid_size) for pid in spec["points"])
        pid_col_w = min(max(50.0, max_pid_w + 8.0), 118.0)

        crit_x = X + pid_col_w + 8.0
        crit_w = (RIGHT - score_col_w - 10.0) - crit_x
        if crit_w < 140:
            raise ValueError(
                f"{qid}: rubric point IDs or score labels leave insufficient column width ({crit_w:.0f}pt). "
                "Shorten point IDs or use print_notes.py."
            )

        rows = []
        for pid, cap in spec["points"].items():
            pid_lines = self._wrap(pid, self.bold, pid_size, pid_col_w - 4.0)
            crit_lines = self._wrap(criteria[pid], self.reg, 9.5, crit_w)
            rows.append((pid_lines, score_texts[pid], crit_lines))
        return rows, pid_size, score_size, crit_x

    def question(self, q):
        qid = q["id"]
        spec = self.rubric["questions"][qid]
        self.current = qid

        title_lines, title_size, title_leading, tag, tag_size, banner_h = self._prepare_question_banner(q, spec)
        page_usable = H - 78 - BOTTOM

        if self.key:
            s = self.key["solutions"][qid]
            rows, pid_size, score_size, crit_x = self._prepare_criteria_layout(qid, spec, s["criteria"])
            criteria_h = sum(9 + 14 * max(len(pl), len(cl)) for pl, _, cl in rows)
            height = (banner_h + 18
                      + len(self._wrap(s["steps"], self.reg, 10.5, CONTENT_W)) * 18
                      + len(self._wrap(self.t["source_prefix"] + s["source"], self.reg, 9, CONTENT_W)) * 15
                      + 5 + criteria_h
                      + len(self._wrap(s["note"], self.reg, 9, CONTENT_W)) * 15)
        else:
            height = banner_h + 18 + len(self._wrap(q["body"], self.reg, 10.5, CONTENT_W)) * 18 + int(q["lines"]) * 21

        if self.y - min(height, page_usable) < BOTTOM and self.y < H - 78:
            if self.y - BOTTOM < banner_h + 70 or height <= page_usable:
                self.new_page()

        self.tint(self.y + 9, banner_h)
        first_baseline = self.y - 10
        for idx, line in enumerate(title_lines):
            self.text(X + 10, first_baseline - idx * title_leading, line, title_size, self.accent, self.bold)
        self.text(RIGHT - 10, first_baseline + 1, tag, tag_size, self.accent, self.bold, True)
        self.y = (self.y + 9) - banner_h - 20

        if not self.key:
            self.paragraph(q["body"])
            for _ in range(int(q["lines"])):
                self.ensure(21)
                self.rule(self.y - 11)
                self.y -= 21
        else:
            self.paragraph(s["steps"])
            self.paragraph(self.t["source_prefix"] + s["source"], 9, 15, MUTED)
            self.y -= 5
            for pid_lines, score_text, crit_lines in rows:
                line_count = max(len(pid_lines), len(crit_lines))
                row_h = 14 * line_count + 9
                self.ensure(min(row_h, page_usable - 30))
                for idx in range(line_count):
                    self.ensure(18)
                    if idx < len(pid_lines):
                        self.text(X, self.y, pid_lines[idx], pid_size, self.accent, self.bold)
                    if idx == 0:
                        self.text(RIGHT, self.y, score_text, score_size, INK, self.bold, True)
                    if idx < len(crit_lines):
                        self.text(crit_x, self.y, crit_lines[idx], 9.5)
                    self.y -= 14
                self.rule(self.y + 5)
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
    parser.add_argument("--lang", choices=("zh", "en"), help="UI language (default: auto-detected)")
    parser.add_argument("-o", "--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        paper, rubric = read(args.paper), read(args.rubric)
        key = read(args.key) if args.key else None
        validate(paper, rubric, key)
        lang = resolve_lang(paper, key, args.lang)
        has_cjk = contains_cjk(paper, key)
        fonts = font_setup(args.font or os.environ.get("EXAM_SPRINT_FONT"), lang="zh" if has_cjk else lang)
        name = paper["exam"] + ".pdf"
        files = {args.out / "papers" / name: Booklet(paper, rubric, fonts, lang=lang).render()}
        if key is not None:
            try:
                files[args.out / "keys" / name] = Booklet(paper, rubric, fonts, key, lang=lang).render()
            except ValueError as exc:
                raise ValueError(
                    f"Grading key layout failed ({exc}). "
                    "Fix the key text or omit --key to export the student paper independently."
                ) from exc
        for path in files:
            check(not path.exists(), f"{path} exists, choose a new output folder")
        for path, data in files.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(data)
            print(path)
    except (ValueError, OSError, ArithmeticError, KeyError, TypeError, AttributeError, ImportError) as exc:
        parser.error(str(exc))
    except Exception as exc:
        if type(exc).__name__ == "TTFError":
            parser.error(str(exc))
        raise


if __name__ == "__main__":
    main()
