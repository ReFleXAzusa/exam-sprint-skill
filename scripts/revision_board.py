#!/usr/bin/env python3
"""Build a standalone, offline review dashboard or a history-only heatmap."""
from __future__ import annotations

import argparse
from decimal import Decimal
import json
import math
from pathlib import Path

if __package__:
    from .check_scores import unique_object
else:
    from check_scores import unique_object


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def label(record, name):
    value = record[name]
    require(isinstance(value, str) and value.strip(), f"missing text: {name}")
    return value


def number(value, minimum=0):
    if type(value) is Decimal:
        require(value.is_finite(), f"invalid number: {value}")
        dec = value
    elif type(value) in (int, float):
        require(math.isfinite(value), f"invalid number: {value}")
        dec = Decimal(str(value))
    else:
        raise ValueError(f"invalid number: {value}")
    min_dec = Decimal(str(minimum))
    require(min_dec <= dec <= Decimal("1000000"), f"invalid number: {value}")
    require(dec == dec.quantize(Decimal("0.01")), f"max two decimal places: {value}")
    return int(dec) if dec == dec.to_integral_value() else float(dec)


def positive_int(value):
    if type(value) is Decimal:
        require(value.is_finite() and value == value.to_integral_value(), f"invalid integer: {value}")
        val = int(value)
    elif type(value) is int:
        val = value
    else:
        raise ValueError(f"invalid integer: {value}")
    require(1 <= val <= 1_000_000, f"invalid integer: {value}")
    return val


def unique(rows, key):
    ids = [label(r, key) for r in rows]
    require(len(ids) == len(set(ids)), f"duplicate {key}")
    return set(ids)


def prepare(data, history_only=False):
    require(type(data["demo"]) is bool, "set demo to true or false")
    topics = data["topics"]
    require(isinstance(topics, list) and topics, "provide a topic list")
    topic_ids = unique(topics, "id")
    unique(topics, "name")
    result = {"course": label(data, "course"), "demo": data["demo"],
              "topics": [{"id": t["id"], "name": t["name"]} for t in topics],
              "papers": [], "historyOnly": history_only}
    papers = data.get("papers", [])
    unique(papers, "id")
    for paper in papers:
        require(type(paper["complete"]) is bool, "paper.complete must be true or false")
        unique(paper["questions"], "id")
        require(bool(paper["questions"]), "omit absent papers instead of adding empty papers")
        questions = []
        for q in paper["questions"]:
            require(q["topic"] in topic_ids, "unknown question topic")
            points = q["points"]
            if points is not None:
                points = number(points, 0.01)
            questions.append({"id": q["id"], "topic": q["topic"], "points": points,
                              "loc": label(q, "loc")})
        result["papers"].append({"id": paper["id"], "source": label(paper, "source"),
                                  "complete": paper["complete"], "questions": questions})
    if history_only:
        require(bool(papers), "supply historical papers for a heatmap")
        return result
    target = data.get("target")
    if target is not None:
        target = number(target)
        require(target <= 100, "target is a percentage")
    result.update(snapshot=label(data, "snapshot"), target=target,
                  tasks=[], attempts=[], errors=[])
    for collection in ("tasks", "attempts", "errors"):
        unique(data.get(collection, []), "id")
    for t in data.get("tasks", []):
        require(type(t["done"]) is bool, "invalid task")
        result["tasks"].append({"id": t["id"], "name": label(t, "name"), "done": t["done"],
                                "minutes": positive_int(t["minutes"]), "detail": label(t, "detail")})
    for record in data.get("attempts", []):
        total = number(record["total"], 0.01)
        score = number(record["score"])
        require(score <= total, "score exceeds maximum")
        result["attempts"].append({"id": record["id"], "total": total, "score": score})
    for error in data.get("errors", []):
        require(error["topic"] in topic_ids, "unknown error topic")
        result["errors"].append({"id": error["id"], "topic": error["topic"],
                                 "reason": label(error, "reason"), "fix": label(error, "fix"),
                                 "lost": number(error["lost"], 0.01)})
    return result


def build(data, history_only=False):
    raw = json.dumps(prepare(data, history_only), ensure_ascii=False, allow_nan=False)
    shell = Path(__file__).with_name("board.html").read_text(encoding="utf-8")
    return shell.replace("/*DATA*/", raw.replace("<", "\\u003c").replace(">", "\\u003e")
                         .replace("&", "\\u0026"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--heatmap", action="store_true", help="omit personal plan, grades and errors")
    parser.add_argument("-o", "--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        require(args.output.suffix.lower() == ".html", "output must end in .html")
        data = json.loads(
            args.source.read_text(encoding="utf-8-sig"),
            object_pairs_hook=unique_object,
            parse_float=Decimal,
            parse_int=Decimal,
            parse_constant=Decimal,
        )
        html = build(data, args.heatmap)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8", newline="\n") as out:
            out.write(html)
        print(args.output)
    except (KeyError, ValueError, TypeError, OSError, OverflowError, ArithmeticError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
