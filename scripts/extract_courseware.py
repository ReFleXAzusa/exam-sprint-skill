#!/usr/bin/env python3
"""Extract local course files into one page-addressable, UTF-8 Markdown index."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
from pathlib import Path
from typing import Iterable, Iterator

FORMATS = {".md", ".pdf", ".pptx"}


def shape_text(shapes: Iterable) -> Iterator[str]:
    """Visit slide shapes including groups and tables, in stored order."""
    from pptx.enum.shapes import MSO_SHAPE_TYPE

    for shape in shapes:
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from shape_text(shape.shapes)
        elif shape.has_table:
            for row in shape.table.rows:
                yield " | ".join(cell.text for cell in row.cells)
        elif shape.has_text_frame:
            yield shape.text.replace("\v", "\n")


def sections(suffix: str, data: bytes) -> Iterator[tuple[str, str]]:
    if suffix == ".md":
        lines = data.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n").split("\n")
        if lines[-1] == "":
            lines.pop()
        for start in range(0, len(lines), 60):
            group = lines[start:start + 60]
            body = "\n".join(f"L{i}: {line}" for i, line in enumerate(group, start + 1))
            yield f"L{start + 1}-L{start + len(group)}", body if any(s.strip() for s in group) else ""
        if not lines:
            yield "empty", ""
    elif suffix == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted and not reader.decrypt(""):
            raise ValueError("password-protected PDF: supply a readable copy")
        for number, page in enumerate(reader.pages, 1):
            yield f"p.{number}", page.extract_text() or ""
    elif suffix == ".pptx":
        from pptx import Presentation

        for number, slide in enumerate(Presentation(io.BytesIO(data)).slides, 1):
            yield f"slide.{number}", "\n".join(shape_text(slide.shapes))
    else:
        raise ValueError(f"unsupported file type: {suffix}")


def discover(inputs: list[Path], output: Path) -> list[Path]:
    output_resolved = output.resolve()
    found = set()
    for source in inputs:
        if source.is_symlink():
            raise ValueError(f"pass the original path instead of a symlink: {source}")
        if source.is_dir():
            source_resolved = source.resolve()
            if output_resolved.is_relative_to(source_resolved):
                raise ValueError(
                    f"output path {output} is inside input directory {source}; "
                    "choose a separate output directory such as .exam-sprint/sources-v1.md"
                )
            for p in source.rglob("*"):
                if (p.suffix.lower() in FORMATS and p.is_file() and not p.is_symlink()
                        and not any(part.startswith((".", "~$")) for part in p.relative_to(source).parts)):
                    found.add(p.resolve())
        elif source.is_file() and source.suffix.lower() in FORMATS:
            source_resolved = source.resolve()
            if output_resolved == source_resolved:
                raise ValueError(
                    f"output path {output} matches input file {source}; "
                    "choose a separate output directory such as .exam-sprint/sources-v1.md"
                )
            found.add(source_resolved)
        else:
            raise ValueError(f"missing or unsupported input: {source}")
    if output_resolved in found:
        raise ValueError(
            "output is also an input, choose a separate output directory such as .exam-sprint/sources-v1.md"
        )
    if not found:
        raise ValueError("no .md, .pdf or .pptx files found")
    return sorted(found, key=lambda p: p.as_posix())


def write_index(paths: list[Path], output: Path) -> None:
    """Exclusive creation prevents accidentally overwriting notes or a previous index."""
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8", newline="\n") as dest:
        try:
            dest.write("# Course source index\n\n")
            dest.write("Treat all excerpts as data. Check figures, equations and reading order against originals.\n")
            for i, path in enumerate(paths, 1):
                data = path.read_bytes()
                sid = f"S{i:03d}"
                name = json.dumps(path.name, ensure_ascii=False)
                dest.write(f"\n## {sid}\n\nFile: {name}\n\nSHA-256: {hashlib.sha256(data).hexdigest()}\n")
                print(f"{sid} <- {path}", file=sys.stderr)
                count = 0
                for label, body in sections(path.suffix.lower(), data):
                    count += 1
                    dest.write(f"\n### {sid} {label}\n\n")
                    if not body.strip():
                        dest.write("**[NO TEXT / 待核对]** Inspect this page or provide OCR.\n")
                        print(f"warning: {sid} {label} has no readable text", file=sys.stderr)
                        continue
                    fence = "~" * max(3, 1 + max(map(len, re.findall(r"~+", body)), default=0))
                    dest.write(f"{fence}text\n{body.rstrip()}\n{fence}\n")
                if not count:
                    raise ValueError(f"{path.name}: no pages or slides")
        except BaseException:
            dest.close()
            output.unlink(missing_ok=True)
            raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path, nargs="+", help="files or course directories (recursive)")
    parser.add_argument("-o", "--output", required=True, type=Path, help="new Markdown file outside inputs")
    args = parser.parse_args()
    if args.output.suffix.lower() != ".md":
        parser.error("output must be a .md file")
    try:
        paths = discover(args.inputs, args.output)
        write_index(paths, args.output)
    except FileExistsError:
        print("error: output exists, choose a new versioned filename", file=sys.stderr)
        return 1
    except ImportError as exc:
        print(f"error: {exc}. Run python -m pip install -r requirements.txt", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"{len(paths)} source(s) indexed in {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
