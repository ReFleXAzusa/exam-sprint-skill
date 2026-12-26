#!/usr/bin/env python3
"""Reconcile a frozen exam point table with one attempt. No semantic grading."""
from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal
from pathlib import Path


def unique_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key!r}")
        result[key] = value
    return result


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object,
                      parse_float=Decimal, parse_int=Decimal, parse_constant=Decimal)


def check(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def mapping(value: object, label: str) -> dict:
    check(isinstance(value, dict) and bool(value), f"{label}: expected nonempty object")
    for key in value:
        check(bool(key.strip()), f"{label}: empty ID")
    return value


def cents(value: object, label: str, *, allow_zero: bool = False) -> int:
    check(isinstance(value, Decimal) and value.is_finite(), f"{label}: expected finite JSON number")
    check(0 <= value <= 1_000_000 and (allow_zero or value > 0), f"{label}: invalid score")
    check(value == value.quantize(Decimal("0.01")), f"{label}: max two decimal places")
    return int(value * 100)


def fmt(value: int) -> str:
    return f"{value // 100}.{value % 100:02d}"


def reconcile(key: dict, attempt: dict) -> list[str]:
    mapping(key, "rubric")
    mapping(attempt, "submission")
    for record, field in ((key, "exam"), (attempt, "attempt")):
        check(isinstance(record.get(field), str) and bool(record[field].strip()), f"missing {field}")
    check(key["exam"] == attempt.get("exam"), "exam/version mismatch")
    total = cents(key.get("total"), "total")
    questions = mapping(key.get("questions"), "questions")
    awards = mapping(attempt.get("awards"), "awards")
    lines = [f"{key['exam']} / {attempt['attempt']}"]
    seen = set()
    full = earned = pending = 0
    for qid, question in questions.items():
        mapping(question, qid)
        limit = cents(question.get("max"), qid)
        points = mapping(question.get("points"), f"{qid}.points")
        subtotal = possible = unresolved = 0
        for pid, maximum in points.items():
            check(pid not in seen, f"repeated point ID: {pid}")
            seen.add(pid)
            cap = cents(maximum, pid)
            possible += cap
            check(pid in awards, f"missing award: {pid}, use null for pending")
            if awards[pid] is None:
                unresolved += cap
                lines.append(f"  pending {qid}.{pid} ({fmt(cap)})")
            else:
                score = cents(awards[pid], pid, allow_zero=True)
                check(score <= cap, f"{pid}: award exceeds maximum")
                subtotal += score
        check(possible == limit, f"{qid}: point sum differs from question maximum")
        full += limit
        earned += subtotal
        pending += unresolved
        interval = f"..{fmt(subtotal + unresolved)}" if unresolved else ""
        lines.append(f"{qid} {fmt(subtotal)}{interval}/{fmt(limit)}")
    check(not (awards.keys() - seen), f"unknown awards: {sorted(awards.keys() - seen)}")
    check(full == total, "question sum differs from exam total")
    if pending:
        lines.append(f"PENDING {fmt(earned)}..{fmt(earned + pending)}/{fmt(total)}")
    else:
        lines.append(f"TOTAL {fmt(earned)}/{fmt(total)}")
    return lines


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rubric", type=Path)
    parser.add_argument("attempt", type=Path)
    args = parser.parse_args()
    try:
        lines = reconcile(read(args.rubric), read(args.attempt))
    except (OSError, ValueError, ArithmeticError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
