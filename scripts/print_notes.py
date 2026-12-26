#!/usr/bin/env python3
"""Render a single private Markdown draft as a local A4 student PDF."""
from __future__ import annotations

import argparse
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

import mistune
from mistune.util import striptags
from pypdf import PdfReader


def check_intake(text):
    """Flag explicit intake prompts without silently cutting study material."""
    for raw in striptags(text).splitlines():
        line = re.sub(r"^[\s\d.、)）(（一二三四五六七八九十：:]+", "", raw).strip()
        if re.match(
            r"(?:(?:还|仍)?需要(?:你|您|学生)(?:补充|提供|确认)|"
            r"(?:请|待|需|需要)(?:你|您)?(?:补充|提供|确认)(?:的|以下|下列)?(?:信息|资料|材料|个人情况)|"
            r"请(?:你|您)?(?:告诉我|回复|提供|补充|确认)(?:一下)?(?:你的|您的)?"
            r"(?:考试日期|考试时间|目标分|目标成绩|每天可|每日可|薄弱章节)|"
            r"(?:还需|尚需|需要|待)?补充信息(?:[：:（(]|$)|"
            r"(?:student intake questionnaire|information needed from you|questions for you)\b)",
            line, re.IGNORECASE,
        ):
            raise ValueError("Move intake questions to the chat reply before printing. "
                             "请把补充信息请求移到聊天回复，保留学习正文后再导出。")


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


def mathml(text, display):
    from latex2mathml.converter import convert

    if re.search(r"\\(?:href|url|includegraphics|html\w+|style|class)\b", text):
        raise ValueError("unsupported link or styling command in math")
    try:
        root = ET.fromstring(convert(text, display=display))
        for tag in root.iter():
            if not tag.tag.startswith("{http://www.w3.org/1998/Math/MathML}"):
                raise ValueError("unexpected formula element")
            tag.tag = tag.tag.split("}", 1)[1]
            if any(attr.lower().startswith("on") or "href" in attr for attr in tag.attrib):
                raise ValueError("unsupported formula attribute")
        if re.search(r"\\[a-zA-Z]+", "".join(root.itertext())):
            raise ValueError("unsupported formula command")
        return ET.tostring(root, encoding="unicode", method="html")
    except Exception as exc:
        raise ValueError(f"check formula {text[:60]!r}: {exc}") from exc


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


def render(source):
    if not source.strip():
        raise ValueError("empty draft")
    renderer = PrintRenderer(escape=True)
    md = mistune.create_markdown(renderer=renderer, plugins=["table", "math", "strikethrough"])
    renderer.register("inline_math", lambda self, text: mathml(text, "inline"))
    renderer.register("block_math", lambda self, text: mathml(text, "block"))
    body = md(source)
    return ('<!doctype html><html lang="zh-CN"><meta charset="utf-8">'
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
            'style-src \'unsafe-inline\'; base-uri \'none\'">'
            '<title>Exam Sprint</title><style>' + STYLE + '</style><body>' + body + '</body></html>')


def browser_path():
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


def export(source: Path, output: Path):
    if source.suffix.lower() != ".md" or output.suffix.lower() != ".pdf":
        raise ValueError("expected a Markdown source and PDF destination")
    if output.exists():
        raise FileExistsError(f"choose a new version: {output}")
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
            raise ValueError(f"browser print failed (exit {proc.returncode})")
        pages = PdfReader(pdf).pages
        if not pages or not any(p.extract_text().strip() for p in pages):
            raise ValueError("no readable pages in output")
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("xb") as stream:
            stream.write(pdf.read_bytes())
        return len(pages)


def main():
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
