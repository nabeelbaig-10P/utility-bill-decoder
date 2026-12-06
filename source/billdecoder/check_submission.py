"""Validate generated level1.csv / level2.csv against the templates and the guide's format rules."""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from billdecoder.schema import LEVEL1_KEYS

L1_HEADER = ["bill_id", "json"]
L2_HEADER = ["bill_id", "question_id", "question", "answer"]
PROVIDERS = {"KE", "LESCO", "IESCO"}
CHARGE_TYPES = {"energy", "fixed", "fpa", "quarterly_adjustment", "surcharge", "meter_rent", "subsidy", "other"}
TAX_TYPES = {"gst", "electricity_duty", "income_tax", "municipal_tax", "other_tax"}
STRING_KEYS = {"provider", "tariff", "bill_month", "reading_date", "issue_date", "due_date"}
NUMBER_KEYS = set(LEVEL1_KEYS) - STRING_KEYS - {"charges", "taxes"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MONTH_RE = re.compile(r"^\d{4}-\d{2}$")
PII_RES = [
    (re.compile(r"\b\d{5}-\d{7}-\d\b"), "CNIC pattern"),
    (re.compile(r"\d{10,}"), "10+ digit number"),
    (re.compile(r"\b(consumer|reference|account|meter)\s*(no|number|#|id)\b", re.I), "identifier label"),
]
NON_ENGLISH = re.compile(r"[؀-ۿݐ-ݿﭐ-﷿ﹰ-﻿]")
MIN_ANSWER_CHARS = 15
BOILERPLATE = "i couldn't read this bill image"


@dataclass(frozen=True)
class CheckLine:
    ok: bool
    message: str

    def __str__(self) -> str:
        return f"{'✓' if self.ok else '✗'} {self.message}"


def _is_num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _read(path: Path) -> tuple[list[list[str]] | None, str | None]:
    try:
        with path.open(encoding="utf-8", newline="") as f:
            return list(csv.reader(f)), None
    except FileNotFoundError:
        return None, f"{path.name} not found"
    except UnicodeDecodeError:
        return None, f"{path.name} is not valid UTF-8"


def _pii(text: str) -> str | None:
    for rx, name in PII_RES:
        if rx.search(text):
            return name
    return None


def _json_problems(obj: object) -> list[str]:
    if not isinstance(obj, dict):
        return ["not a JSON object"]
    p: list[str] = []
    if list(obj.keys()) != list(LEVEL1_KEYS):
        p.append("keys missing, extra or out of guide order")
        return p
    if obj["provider"] is not None and obj["provider"] not in PROVIDERS:
        p.append(f"provider {obj['provider']!r} not KE/LESCO/IESCO/null")
    for k in ("tariff",):
        if obj[k] is not None and not isinstance(obj[k], str):
            p.append(f"{k} must be a string or null")
    for k in ("reading_date", "issue_date", "due_date"):
        if obj[k] is not None and not (isinstance(obj[k], str) and DATE_RE.match(obj[k])):
            p.append(f"{k} not YYYY-MM-DD")
    if obj["bill_month"] is not None and not (isinstance(obj["bill_month"], str) and MONTH_RE.match(obj["bill_month"])):
        p.append("bill_month not YYYY-MM")
    for k in NUMBER_KEYS:
        if obj[k] is not None and not _is_num(obj[k]):
            p.append(f"{k} must be a number or null, got {type(obj[k]).__name__}")
    for key, allowed in (("charges", CHARGE_TYPES), ("taxes", TAX_TYPES)):
        if not isinstance(obj[key], list):
            p.append(f"{key} must be a list")
            continue
        for e in obj[key]:
            if not isinstance(e, dict) or set(e) != {"type", "amount"}:
                p.append(f"{key} entry must have exactly type and amount")
            elif e["type"] not in allowed:
                p.append(f"{key} type {e['type']!r} not allowed")
            elif e["amount"] is not None and not _is_num(e["amount"]):
                p.append(f"{key} amount must be a number or null")
    return p


def check(templates_dir: Path, out_dir: Path) -> list[CheckLine]:
    templates_dir, out_dir = Path(templates_dir), Path(out_dir)
    lines: list[CheckLine] = []

    def add(ok: bool, msg: str) -> None:
        lines.append(CheckLine(ok, msg))

    for name, header in (("level1.csv", L1_HEADER), ("level2.csv", L2_HEADER)):
        n = len(header)
        trows, terr = _read(templates_dir / name)
        orows, oerr = _read(out_dir / name)
        if terr or trows is None:
            add(False, f"{name}: template: {terr}")
            continue
        if oerr or orows is None:
            add(False, f"{name}: output: {oerr}")
            continue
        add(True, f"{name}: UTF-8, readable with csv.reader")
        add(bool(orows) and orows[0] == header, f"{name}: header is {','.join(header)}")
        thead, tbody = trows[:1], trows[1:]
        obody = orows[1:]
        add(len(obody) == len(tbody), f"{name}: row count {len(obody)} matches template {len(tbody)}")
        bad_shape = [i + 2 for i, r in enumerate(obody) if len(r) != n]
        add(not bad_shape, f"{name}: every row has {n} columns" + (f" (bad rows {bad_shape[:5]})" if bad_shape else ""))
        keyn = n - 1
        mism = [i + 2 for i, (a, b) in enumerate(zip(obody, tbody)) if a[:keyn] != b[:keyn]]
        add(not mism, f"{name}: ids and questions identical to template, same order"
            + (f" (first mismatches at rows {mism[:5]})" if mism else ""))
        cells = [(i + 2, r[-1], r[0]) for i, r in enumerate(obody) if len(r) == n]
        empty = [i for i, c, _ in cells if not c.strip()]
        add(not empty, f"{name}: no empty {header[-1]} cell" + (f" (rows {empty[:5]})" if empty else ""))
        pii = [(i, w) for i, c, _ in cells if (w := _pii(c))]
        add(not pii, f"{name}: no personal identifiers found" + (f" (rows {pii[:5]})" if pii else ""))
        if name == "level1.csv":
            problems: list[str] = []
            for i, c, _ in cells:
                if not c.strip():
                    continue
                if "\n" in c or "\r" in c:
                    problems.append(f"row {i}: JSON spans multiple lines")
                try:
                    obj = json.loads(c)
                except ValueError:
                    problems.append(f"row {i}: JSON does not parse")
                    continue
                problems += [f"row {i}: {x}" for x in _json_problems(obj)]
            add(not problems, "level1.csv: JSON valid, 18 keys in guide order, types correct"
                + ("" if not problems else " (" + "; ".join(problems[:5]) + ")"))
        else:
            foreign = [i for i, c, _ in cells if NON_ENGLISH.search(c)]
            add(not foreign, "level2.csv: answers are English (no Arabic/Urdu script)"
                + (f" (rows {foreign[:5]})" if foreign else ""))
            thin = [i for i, c, _ in cells if c.strip() and
                    (len(c.strip()) < MIN_ANSWER_CHARS or BOILERPLATE in c.lower())]
            add(not thin, "level2.csv: no answer is boilerplate-only"
                + (f" (rows {thin[:5]})" if thin else ""))
    return lines


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m billdecoder.check_submission")
    ap.add_argument("--templates", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(argv)
    lines = check(a.templates, a.out)
    for ln in lines:
        print(ln)
    bad = sum(not ln.ok for ln in lines)
    print(f"\n{'PASS' if not bad else 'FAIL'}: {len(lines) - bad}/{len(lines)} checks passed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
