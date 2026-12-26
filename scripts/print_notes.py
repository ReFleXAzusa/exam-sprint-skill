#!/usr/bin/env python3
"""Render a single private Markdown draft as a local A4 student PDF."""
from __future__ import annotations

import argparse
from html.parser import HTMLParser
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from xml.etree import ElementTree as ET

# Optional dependencies installed alongside a local skill stay isolated.
local = Path(__file__).resolve().parents[1] / ".pdfdeps"
if local.is_dir():
    sys.path.append(str(local))

INTAKE_ERROR = (
    "Move intake questions to the chat reply before printing. "
    "请把补充信息请求移到聊天回复，保留学习正文后再导出。"
)

_INTAKE_LINE_RE = re.compile(
    r"(?:(?:还|仍)?需要(?:你|您|学生)(?:补充|提供|确认|告知|回复|上传|填写)|"
    r"请(?:你|您)?(?:补充|提供|确认|填写|告知|告诉我|回复|上传)(?:一下)?(?:的|以下|下列|你的|您的)?"
    r"(?:信息|资料|材料|个人情况|考试日期|考试时间|考试倒计时|目标分|目标成绩|每天可|每日可|可用时间|薄弱章节|薄弱点|薄弱项|学习情况)|"
    r"(?:还需|尚需|需要|待)?补充(?:的)?(?:个人)?信息(?:[：:（(\s]|$)|"
    r"(?:请你|请您)?(?:直接回复|按以下格式回复|填写以下|填入)|"
    r"回复示例(?:[：:（(\s]|$)|"
    r"请你填写|请您填写|等你回复|待你确认|"
    r"(?:student intake questionnaire|information needed from you|questions for you)\b|"
    r"please\s+(?:provide|share|confirm|tell me|reply with)\s+your\s+"
    r"(?:exam date|target score|available (?:time|minutes)|study time|weak (?:topics|chapters)|missing (?:notes|slides|materials))\b|"
    r"before we (?:start|proceed|build a plan),?\s*please\s+(?:share|provide|tell me)\b)",
    re.IGNORECASE,
)

_INTAKE_FIELD_RE = re.compile(
    r"(?:考试日期|考试时间|考试倒计时|距离考试|目标分|目标成绩|目标等级|"
    r"每天可|每日可|每天能|可用时间|可用分钟|复习时间|薄弱章节|薄弱点|薄弱项|最不熟|已复习|当前进度|"
    r"\b(?:exam date|days left|target score|target grade|daily (?:study )?time|"
    r"available (?:time|minutes)|weak (?:topics|chapters|areas))\b)",
    re.IGNORECASE,
)

_BLANK_CELL_RE = re.compile(
    r"^(?:[\s_—–\-·•.…/\\()（）\[\]【】？?]*|"
    r"[（(]?\s*(?:待填|待填写|请填写|请你填写|请补充|请回复|待补充|待确认|填这里|填写|"
    r"tbd|to be filled|your answer|your input|fill in)\s*[）)]?)$",
    re.IGNORECASE,
)

_INTAKE_TABLE_HEADER_RE = re.compile(
    r"(?:待填|请填|填写|回复|你的回答|你的情况|个人情况|待补充|your\s+(?:answer|input|info)|fill\s*in)",
    re.IGNORECASE,
)

_BLOCK_MATH_PATTERN = (
    r"^ {0,3}\$\$(?P<math_text_single>[^\n]*?)\$\$[ \t]*(?:\n|$)|"
    r"^ {0,3}\$\$[ \t]*\n(?P<math_text_multi>[\s\S]*?)\n\$\$[ \t]*(?:\n|$)"
)

_CURRENCY_HEAD_RE = re.compile(r"^(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?")
_MATH_CONTINUATION_RE = re.compile(
    r"^(?:\s*[+\-*/=<>^_\\|!&~%×÷±≤≥≠≈·⋅(]|"
    r"[A-Za-z](?:[^A-Za-z]|$)|"
    r"\s+(?:mod|div)\b)",
)
_CURRENCY_TAIL_RE = re.compile(
    r"^(?:[\u4e00-\u9fff，。、；：！？）】》』”’]|"
    r"[)\]}]|"
    r"(?:USD|EUR|GBP|CNY|RMB|HKD|JPY|CAD|AUD|k|M|B)(?:[^A-Za-z0-9]|$)|"
    r"[,;:\s]+(?:[\u4e00-\u9fff]|[A-Za-z]{2,}))",
)


def _require_module(name: str, package: str | None = None):
    try:
        return __import__(name)
    except ImportError as exc:
        pkg = package or name
        raise ImportError(
            f"Missing optional dependency '{pkg}'. Run: python -m pip install -r requirements.txt"
        ) from exc


def _strip_html(text: str) -> str:
    return re.sub(r"<[^>]+>", "", text)


def check_intake(text: str) -> None:
    """Flag explicit user-directed intake prompts without cutting objective study material."""
    for raw in _strip_html(text).splitlines():
        line = re.sub(r"^[\s\d.、)）(（一二三四五六七八九十：:*•\-]+", "", raw).strip()
        if line and _INTAKE_LINE_RE.match(line):
            raise ValueError(INTAKE_ERROR)


class _TableExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.headers: list[list[str]] = []
        self.rows: list[list[str]] = []
        self._in_thead = False
        self._in_cell = False
        self._current_row: list[str] | None = None
        self._cell_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag == "thead":
            self._in_thead = True
        elif tag == "tr":
            self._current_row = []
        elif tag in ("th", "td"):
            self._in_cell = True
            self._cell_parts = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "thead":
            self._in_thead = False
        elif tag in ("th", "td") and self._in_cell:
            cell = "".join(self._cell_parts).strip()
            if self._current_row is not None:
                self._current_row.append(cell)
            self._in_cell = False
            self._cell_parts = []
        elif tag == "tr" and self._current_row is not None:
            if self._in_thead:
                self.headers.append(self._current_row)
            else:
                self.rows.append(self._current_row)
            self._current_row = None

    def handle_data(self, data: str) -> None:
        if self._in_cell:
            self._cell_parts.append(data)


def check_intake_table(table_html: str) -> None:
    """Reject Markdown tables that solicit student intake parameters while preserving study tables."""
    parser = _TableExtractor()
    parser.feed(table_html)
    all_rows = parser.headers + parser.rows
    for row in all_rows:
        for cell in row:
            check_intake(cell)

    header_has_prompt = any(
        _INTAKE_TABLE_HEADER_RE.search(cell)
        for row in parser.headers
        for cell in row
    )
    blank_intake_rows = 0
    for row in parser.rows:
        if len(row) < 2:
            continue
        has_intake_field = any(_INTAKE_FIELD_RE.search(cell) for cell in row)
        has_blank_cell = any(_BLANK_CELL_RE.match(cell) for cell in row[1:])
        if has_intake_field and has_blank_cell:
            blank_intake_rows += 1

    if blank_intake_rows >= 2 or (blank_intake_rows >= 1 and header_has_prompt):
        raise ValueError(INTAKE_ERROR)


def _find_unescaped(src: str, needle: str, start: int, stop_at_newline: bool = False) -> int:
    pos = start
    end = len(src)
    while pos < end:
        ch = src[pos]
        if stop_at_newline and ch == "\n":
            return -1
        if ch == "\\":
            pos += 2
            continue
        if src.startswith(needle, pos):
            return pos
        pos += 1
    return -1


def _looks_like_currency_span(candidate: str) -> bool:
    """Return True when a $...$ candidate starts with a currency amount followed by prose."""
    match = _CURRENCY_HEAD_RE.match(candidate)
    if not match:
        return False
    rest = candidate[match.end():]
    if not rest:
        return False
    if _MATH_CONTINUATION_RE.match(rest):
        return False
    return bool(_CURRENCY_TAIL_RE.match(rest))


def _parse_block_math(block, m, state):
    text = m.group("math_text_single")
    if text is None:
        text = m.group("math_text_multi")
    state.append_token({"type": "block_math", "raw": text})
    return m.end()


def _parse_inline_math(inline, m, state):
    src = state.src
    pos = m.start()

    if src.startswith("$$", pos):
        end = _find_unescaped(src, "$$", pos + 2, stop_at_newline=False)
        if end != -1 and src[pos + 2:end].strip():
            state.append_token({"type": "block_math", "raw": src[pos + 2:end]})
            return end + 2
        state.append_token({"type": "text", "raw": "$$"})
        return pos + 2

    if pos + 1 < len(src) and src[pos + 1] == "`":
        bt = re.match(r"\$(?P<ticks>`+)(?P<body>[\s\S]*?)(?P=ticks)\$", src[pos:])
        if bt and bt.group("body").strip():
            state.append_token({"type": "inline_math", "raw": bt.group("body")})
            return pos + bt.end()

    if pos + 1 >= len(src) or src[pos + 1].isspace():
        state.append_token({"type": "text", "raw": "$"})
        return pos + 1

    end = _find_unescaped(src, "$", pos + 1, stop_at_newline=True)
    if end == -1:
        state.append_token({"type": "text", "raw": "$"})
        return pos + 1

    candidate = src[pos + 1:end]
    if (not candidate
            or candidate[-1].isspace()
            or (end + 1 < len(src) and src[end + 1].isdigit())
            or _looks_like_currency_span(candidate)):
        state.append_token({"type": "text", "raw": "$"})
        return pos + 1

    state.append_token({"type": "inline_math", "raw": candidate})
    return end + 1


def _currency_safe_math_plugin(md) -> None:
    md.block.register("block_math", _BLOCK_MATH_PATTERN, _parse_block_math, before="list")
    md.block.insert_rule(md.block.block_quote_rules, "block_math", before="list")
    md.block.insert_rule(md.block.list_rules, "block_math", before="list")
    md.inline.register("inline_math", r"\$", _parse_inline_math, before="codespan")


def mathml(text: str, display: str) -> str:
    _require_module("latex2mathml")
    from latex2mathml.converter import convert

    if re.search(r"\\(?:href|url|includegraphics|html\w+|style|class)\b", text):
        raise ValueError(f"unsupported link or styling command in formula {text[:80]!r}")
    try:
        root = ET.fromstring(convert(text, display=display))
        for tag in root.iter():
            if not tag.tag.startswith("{http://www.w3.org/1998/Math/MathML}"):
                raise ValueError("unexpected formula element")
            tag.tag = tag.tag.split("}", 1)[1]
            if any(attr.lower().startswith("on") or "href" in attr for attr in tag.attrib):
                raise ValueError("unsupported formula attribute")
        leftover = sorted(set(re.findall(r"\\[a-zA-Z]+", "".join(root.itertext()))))
        if leftover:
            raise ValueError(f"unsupported formula command(s): {', '.join(leftover)}")
        return ET.tostring(root, encoding="unicode", method="html")
    except Exception as exc:
        raise ValueError(f"check formula {text[:80]!r}: {exc}") from exc


STYLE = """
@page {
  size:A4;
  margin:21mm 17mm 19mm;
  @top-left {content:"EXAM   SPRINT";color:#00665e;font:bold 9pt Arial}
  @top-right {content:"STUDY    /    NOTES";color:#51746d;font:8pt Arial}
  @bottom-right {content:counter(page) "   /   " counter(pages);font:9pt Arial;color:#00665e}
}
body{margin:0;color:#20373d;font:10.5pt/1.72 "Microsoft YaHei","PingFang SC","Noto Sans CJK SC",sans-serif;overflow-wrap:anywhere}
h1,h2,h3,h4,h5,h6{break-after:avoid;line-height:1.4;margin:1em 0 .48em}
h1{font-size:21pt;border-top:2px solid #00665e;padding-top:13pt;margin-top:0}
h2{font-size:14pt;background:#e9f4f0;color:#08594f;padding:6pt 9pt;border-left:3pt solid #087465}
h3{font-size:12pt;color:#096659}p{margin:5pt 0;widows:2;orphans:2}
blockquote{margin:10pt 0;padding:3pt 10pt;border-left:2pt solid #d69a61;background:#fcf6ef}
table{border-collapse:collapse;width:100%;font-size:9.3pt;line-height:1.55;margin:9pt 0}
thead{display:table-header-group;background:#155a53;color:white}
tr,li,math,pre{break-inside:avoid}th,td{padding:5pt 7pt;text-align:left;border:1px solid #d4e4df}
tbody tr:nth-child(even){background:#f4f8f6}strong{color:#0a4b43}th strong{color:white}
ul,ol{padding-left:19pt;margin:5pt 0}li{margin-bottom:3pt}hr{border:0;border-top:1px solid #c5dcd5}
code{font-family:Consolas,monospace;font-size:.92em}pre{background:#f1f6f4;padding:8pt;white-space:pre-wrap}
math{font-family:"Cambria Math","STIX Two Math",math;font-size:1.09em}
math[display=block]{margin:10pt auto}
*{print-color-adjust:exact}
"""


def render(source: str) -> str:
    if not source.strip():
        raise ValueError("empty draft")
    mistune = _require_module("mistune")

    class PrintRenderer(mistune.HTMLRenderer):
        def heading(self, text, level, **attrs):
            check_intake(text)
            return super().heading(text, level, **attrs)

        def paragraph(self, text):
            check_intake(text)
            return super().paragraph(text)

        def list_item(self, text):
            check_intake(text)
            return super().list_item(text)

        def link(self, text, url, title=None):
            # Keep visible source labels without exposing private filesystem links.
            return text

        def image(self, text, url, title=None):
            raise ValueError("External images are not embedded. Resolve the figure before printing.")

    renderer = PrintRenderer(escape=True)
    md = mistune.create_markdown(
        renderer=renderer,
        plugins=["table", "strikethrough", _currency_safe_math_plugin],
    )
    renderer.register("inline_math", lambda self, text: mathml(text, "inline"))
    renderer.register("block_math", lambda self, text: mathml(text, "block"))

    def checked_table(self, text):
        html_table = "<table>\n" + text + "</table>\n"
        check_intake_table(html_table)
        return html_table

    renderer.register("table", checked_table)
    body = md(source)
    return ('<!doctype html><html lang="zh-CN"><meta charset="utf-8">'
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
            'style-src \'unsafe-inline\'; base-uri \'none\'">'
            '<title>Exam Sprint</title><style>' + STYLE + '</style><body>' + body + '</body></html>')


def browser_path() -> str:
    candidates = [
        os.environ.get("EXAM_SPRINT_BROWSER"),
        *[shutil.which(x) for x in ("google-chrome", "chromium", "chromium-browser", "msedge")],
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    ]
    for folder in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        if folder in os.environ:
            for name in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe"):
                candidates.append(Path(os.environ[folder]) / name)
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return str(Path(candidate).resolve())
    raise ValueError("Chrome or Edge required. Set EXAM_SPRINT_BROWSER to its executable path.")


def export(source: Path, output: Path) -> int:
    if source.suffix.lower() != ".md" or output.suffix.lower() != ".pdf":
        raise ValueError("expected a Markdown source and PDF destination")
    if output.exists():
        raise FileExistsError(f"choose a new version: {output}")
    pypdf = _require_module("pypdf")
    html = render(source.read_text(encoding="utf-8-sig"))
    with tempfile.TemporaryDirectory(prefix="sprint-print-", ignore_cleanup_errors=True) as tmp:
        root = Path(tmp)
        draft, pdf = root / "draft.html", root / "notes.pdf"
        draft.write_text(html, encoding="utf-8")
        args = [browser_path(), "--headless", "--no-first-run", "--disable-extensions",
                "--disable-background-networking", "--disable-sync", "--no-pdf-header-footer",
                f"--user-data-dir={root / 'profile'}", f"--print-to-pdf={pdf}", draft.as_uri()]
        proc = subprocess.run(args, capture_output=True, timeout=90,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if proc.returncode or not pdf.exists():
            detail = (proc.stderr or b"").decode("utf-8", errors="replace").strip().splitlines()
            hint = f": {detail[-1][:160]}" if detail else ""
            raise ValueError(f"browser print failed (exit {proc.returncode}){hint}")
        pages = pypdf.PdfReader(pdf).pages
        if not pages or not any(p.extract_text().strip() for p in pages):
            raise ValueError("no readable pages in output")
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("xb") as stream:
            stream.write(pdf.read_bytes())
        return len(pages)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("-o", "--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        pages = export(args.source, args.output)
        print(f"{pages} page(s): {args.output}")
    except (OSError, ValueError, ImportError, subprocess.TimeoutExpired) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
