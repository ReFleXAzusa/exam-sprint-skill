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

_INTAKE_LINE_START_RE = re.compile(
    r"(?:(?:还需|尚需|需要|待)?补充(?:的)?(?:个人)?信息(?:[：:（(\s]|$)|"
    r"请你填写$|请您填写$|回复示例(?:[：:（(\s]|$)|"
    r"(?:reply example|sample reply|example reply|reply in chat|information to confirm|"
    r"missing information to confirm|details needed from you)(?:[:(\s]|$))",
    re.IGNORECASE,
)

_INTAKE_SEARCH_RE = re.compile(
    r"(?:(?:还|仍)?需要(?:你|您)(?:补充|提供|确认|告知|回复|上传|发送|填写)|"
    r"(?:还|仍)?需要学生(?:补充|提供|确认|上传|告知)[^。！？\n]{0,12}(?:信息|资料|材料|课件|讲义|参数|情况)|"
    r"(?:你|您)的?(?:考试日期|考试时间|目标分数?|目标成绩)(?:是|在|定在)?(?:哪天|哪一天|几月|什么时候|多少|几分)|"
    r"(?:你|您)(?:每天|每日)(?:能|可以|可)(?:投入|安排|拿出|复习|学习)?多少(?:分钟|小时|时间)|"
    r"请(?:你|您)?(?:补充|上传|提供|发送)(?:以下|下列|缺少的)?(?:资料|材料)(?:[：:，。！？\s]|$)|"
    r"请(?:你|您)?(?:补充|提供|确认|填写|告知|告诉我|回复|上传|发送|补发)(?:一下)?(?:的|以下|下列|你的|您的)?"
    r"[^。！？\n]{0,14}(?:信息|个人情况|考试日期|考试时间|考试倒计时|目标分|目标成绩|每天可|每日可|可用时间|薄弱章节|薄弱点|薄弱项|学习情况|课件|讲义|大纲|笔记|真题|试卷|缺页)|"
    r"(?:能|可以|能否|方便)(?:补发|补充|上传|发一下|发我|提供)[^。！？\n]{0,16}(?:讲义|课件|大纲|笔记|真题|资料|材料|信息|日期|时间)(?:吗|么)?[？?]|"
    r"(?:可以直接回复|请直接回复|请按以下格式回复|等你回复|待你确认|请在聊天中回复)|"
    r"\b(?:student intake questionnaire|information needed from you|questions for you)\b|"
    r"\b(?:what(?:'s| is| are)|when is|please\s+(?:provide|share|confirm|tell me|reply with|let me know))\s+your\s+"
    r"(?:exam date|exam\b|target score|target grade|available (?:study )?(?:time|minutes)|daily (?:study )?(?:time|minutes)|study (?:time|budget)|weak(?:est)? (?:topics?|chapters?|areas?)|missing (?:notes|slides|materials|syllabus))\b|"
    r"\bhow many\s+(?:minutes|hours|days)\s+(?:do you have|can you study)\b|"
    r"\b(?:could|can)\s+you\s+(?:please\s+)?(?:upload|share|send|attach|provide)\b[^.!?\n]{0,30}\b(?:slides|notes|syllabus|lecture|chapter|materials|past papers|exam date|target score)\b|"
    r"\bplease\s+(?:upload|send|attach|share)\s+(?:(?:the|your)\s+)?(?:missing\s+)?(?:chapter\s+\w+\s+)?(?:slides|notes|syllabus|lecture\s+notes|past\s+papers)\b|"
    r"\bbefore we (?:start|proceed|build a plan),?\s*please\s+(?:share|provide|tell me)\b)",
    re.IGNORECASE,
)

_INTAKE_FIELD_RE = re.compile(
    r"(?:考试日期|考试时间|考试倒计时|距离考试|目标分|目标成绩|目标等级|"
    r"每天可|每日可|每天能|可用时间|可用分钟|复习时间|薄弱章节|薄弱点|薄弱项|最不熟|已复习|当前进度|"
    r"\b(?:exam date|days left|target score|target grade|daily (?:study )?(?:time|minutes)|"
    r"available (?:study )?(?:time|minutes)|study budget|current progress|weak(?:est)? (?:topics?|chapters?|areas?))\b)",
    re.IGNORECASE,
)

_REMARK_COL_RE = re.compile(
    r"^(?:备注|说明|附注|注释|示例|举例|填写示例|参考示例|notes?|remarks?|comments?|examples?|samples?)$",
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
_LATEX_TEXT_CMD_RE = re.compile(r"\\(?:text|mathrm|mbox|operatorname)\s*\{[^{}]*\}")
_CJK_OR_FULLWIDTH_RE = re.compile(r"[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]")
_CURRENCY_CODE_RE = re.compile(
    r"^\s*(?:USD|EUR|GBP|CNY|RMB|HKD|JPY|CAD|AUD)(?:[^A-Za-z0-9]|$)"
)
_UNIT_PRICE_PROSE_RE = re.compile(
    # A complete $1/xy$ is math. A unit price needs evidence of surrounding prose.
    r"^/[A-Za-z]{2,}\b(?:\s*[,;:]|\s+[A-Za-z]{2,})"
)
_MATH_FUNCS = {"sin", "cos", "tan", "cot", "sec", "csc", "log", "ln", "exp", "sqrt", "max", "min", "mod", "div", "cm", "mm", "km", "kg", "mg", "ml", "hz"}
_ENGLISH_PROSE_CLAUSE_RE = re.compile(r"[,;]\s*[A-Za-z]{2,}\s+[A-Za-z]{2,}")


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
        if line and (_INTAKE_LINE_START_RE.match(line) or _INTAKE_SEARCH_RE.search(line)):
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
    """Reject horizontal or vertical Markdown tables soliciting student intake parameters."""
    parser = _TableExtractor()
    parser.feed(table_html)
    all_rows = parser.headers + parser.rows
    for row in all_rows:
        for cell in row:
            check_intake(cell)

    header_row = parser.headers[0] if parser.headers else []
    remark_cols = {
        idx for idx, cell in enumerate(header_row)
        if _REMARK_COL_RE.match(cell.strip())
    }

    # Horizontal intake table: intake fields in header row, blank cells in data rows.
    horizontal_intake_cols = [
        idx for idx, cell in enumerate(header_row)
        if _INTAKE_FIELD_RE.search(cell)
    ]
    if horizontal_intake_cols and parser.rows:
        for col in horizontal_intake_cols:
            col_cells = [row[col] for row in parser.rows if col < len(row)]
            if col_cells and all(_BLANK_CELL_RE.match(c) for c in col_cells):
                raise ValueError(INTAKE_ERROR)

    # Example and note columns cannot stand in for the student's response.
    response_cols = {i for i, title in enumerate(header_row)
                     if i and i not in remark_cols and _INTAKE_TABLE_HEADER_RE.search(title)}
    for row in parser.rows:
        if len(row) < 2 or not _INTAKE_FIELD_RE.search(row[0]):
            continue
        value_cells = [cell for idx, cell in enumerate(row[1:], 1)
                       if idx not in remark_cols and (not response_cols or idx in response_cols)]
        if value_cells and all(_BLANK_CELL_RE.match(cell) for cell in value_cells):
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


def _has_unbalanced_parens(text: str) -> bool:
    depth = 0
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth < 0:
                return True
    return depth != 0


def _looks_like_currency_span(candidate: str) -> bool:
    """Return True when a $...$ candidate starts with a currency amount followed by prose."""
    match = _CURRENCY_HEAD_RE.match(candidate)
    if not match:
        return False
    rest = candidate[match.end():]
    if not rest:
        return False
    bare_rest = _LATEX_TEXT_CMD_RE.sub("", rest)
    if _CJK_OR_FULLWIDTH_RE.search(bare_rest):
        return True
    if _has_unbalanced_parens(bare_rest):
        return True
    if _CURRENCY_CODE_RE.match(bare_rest):
        return True
    if _ENGLISH_PROSE_CLAUSE_RE.search(bare_rest):
        return True
    m_unit = _UNIT_PRICE_PROSE_RE.match(bare_rest)
    if m_unit:
        unit_word = re.match(r"^/([A-Za-z]+)", bare_rest).group(1).lower()
        if unit_word not in _MATH_FUNCS:
            return True
    return False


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
menclose[notation~="box"]{display:inline-block;border:.85pt solid currentColor;padding:1pt 3pt;margin:0 1pt;border-radius:1pt}
menclose[notation~="updiagonalstrike"]{display:inline-block;padding:0 2pt;background:linear-gradient(to top left,transparent calc(50% - .65pt),currentColor calc(50% - .25pt),currentColor calc(50% + .25pt),transparent calc(50% + .65pt))}
menclose[notation~="downdiagonalstrike"]{display:inline-block;padding:0 2pt;background:linear-gradient(to top right,transparent calc(50% - .65pt),currentColor calc(50% - .25pt),currentColor calc(50% + .25pt),transparent calc(50% + .65pt))}
menclose[notation~="updiagonalstrike"][notation~="downdiagonalstrike"]{background:linear-gradient(to top left,transparent calc(50% - .65pt),currentColor calc(50% - .25pt),currentColor calc(50% + .25pt),transparent calc(50% + .65pt)),linear-gradient(to top right,transparent calc(50% - .65pt),currentColor calc(50% - .25pt),currentColor calc(50% + .25pt),transparent calc(50% + .65pt))}
menclose[notation~="horizontalstrike"]{display:inline-block;text-decoration:line-through}
*{print-color-adjust:exact}
"""


def _detect_lang(source: str, explicit: str | None = None) -> str:
    if explicit is not None:
        if explicit not in ("zh", "en"):
            raise ValueError("lang must be 'zh' or 'en'")
        return explicit
    return "zh" if re.search(r"[\u4e00-\u9fff]", source) else "en"


def render(source: str, lang: str | None = None) -> str:
    if not source.strip():
        raise ValueError("empty draft")
    resolved_lang = _detect_lang(source, lang)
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
    html_lang = "en" if resolved_lang == "en" else "zh-CN"
    style = STYLE
    if resolved_lang == "en":
        style = style.replace(
            'font:10.5pt/1.72 "Microsoft YaHei","PingFang SC","Noto Sans CJK SC",sans-serif',
            'font:10.5pt/1.62 "Segoe UI","Helvetica Neue",Arial,"Microsoft YaHei","Noto Sans CJK SC",sans-serif',
        )
    return (f'<!doctype html><html lang="{html_lang}"><meta charset="utf-8">'
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
            'style-src \'unsafe-inline\'; base-uri \'none\'">'
            '<title>Exam Sprint</title><style>' + style + '</style><body>' + body + '</body></html>')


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


def export(source: Path, output: Path, lang: str | None = None) -> int:
    if source.suffix.lower() != ".md" or output.suffix.lower() != ".pdf":
        raise ValueError("expected a Markdown source and PDF destination")
    if output.exists():
        raise FileExistsError(f"choose a new version: {output}")
    pypdf = _require_module("pypdf")
    html = render(source.read_text(encoding="utf-8-sig"), lang=lang)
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
    parser.add_argument("--lang", choices=("zh", "en"), help="HTML language/font preset (default: auto-detected)")
    parser.add_argument("-o", "--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        pages = export(args.source, args.output, lang=args.lang)
        print(f"{pages} page(s): {args.output}")
    except (OSError, ValueError, ImportError, subprocess.TimeoutExpired) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
