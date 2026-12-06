"""Batch runner: templates in, level1.csv + level2.csv + run_report.md out."""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from billdecoder.schema import LEVEL1_KEYS

IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".heic")
FILLER_ANSWER = "I couldn't read this bill image, so I can't answer this question."
Progress = Callable[[str, str, float], None]


@dataclass
class BillOutcome:
    bill_id: str
    ok: bool
    seconds: float
    error: str | None = None
    uncertain: list[str] = field(default_factory=list)
    failed_checks: list[str] = field(default_factory=list)


@dataclass
class BatchReport:
    outcomes: list[BillOutcome]
    level1_path: Path
    level2_path: Path
    report_path: Path

    @property
    def failed(self) -> list[str]:
        return [o.bill_id for o in self.outcomes if not o.ok]


def _default_read(image_bytes: bytes, filename: str, use_cache: bool = True) -> Any:
    from billdecoder.pipeline import read_bill
    return read_bill(image_bytes, filename, use_cache=use_cache)


def _default_answer(result: Any, question: str, use_cache: bool = True) -> Any:
    from billdecoder.pipeline import answer_question
    return answer_question(result, question, use_cache=use_cache)


def _default_to_cell(level1: dict) -> str:
    try:
        from billdecoder.level1 import to_csv_cell
        return to_csv_cell(level1)
    except ImportError:
        return json.dumps(level1, ensure_ascii=False, separators=(",", ":"))


def find_image(bills_dir: Path, bill_id: str) -> Path | None:
    for p in sorted(bills_dir.iterdir()):
        if p.is_file() and p.stem.lower() == bill_id.lower() and p.suffix.lower() in IMAGE_EXTS:
            return p
    return None


def empty_level1() -> dict:
    return {k: ([] if k in ("charges", "taxes") else None) for k in LEVEL1_KEYS}


def _read_csv(path: Path) -> list[list[str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.reader(f))


def _write_csv(path: Path, rows: list[list[str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows(rows)


def _fields(result: Any, attr: str) -> Any:
    return getattr(result, attr, None)


def run_batch(bills_dir: Path, templates_dir: Path, out_dir: Path, *,
              read_fn: Callable[..., Any] | None = None,
              answer_fn: Callable[..., Any] | None = None,
              use_cache: bool = True, progress: Progress | None = None,
              max_workers: int = 4, to_cell: Callable[[dict], str] | None = None) -> BatchReport:
    bills_dir, templates_dir, out_dir = Path(bills_dir), Path(templates_dir), Path(out_dir)
    read_fn = read_fn or _default_read
    answer_fn = answer_fn or _default_answer
    to_cell = to_cell or _default_to_cell
    out_dir.mkdir(parents=True, exist_ok=True)

    t1 = _read_csv(templates_dir / "level1.csv")
    t2 = _read_csv(templates_dir / "level2.csv")
    ids: list[str] = []
    for r in t1[1:] + t2[1:]:
        if r and r[0] not in ids:
            ids.append(r[0])
    questions: dict[str, list[str]] = {i: [] for i in ids}
    for r in t2[1:]:
        if r:
            questions[r[0]].append(r[2])

    def process(bill_id: str) -> tuple[str, dict[str, str], BillOutcome]:
        start = time.monotonic()
        step = f"bill:{bill_id}"
        if progress:
            progress(step, f"Reading {bill_id}", 0.0)
        try:
            path = find_image(bills_dir, bill_id)
            if path is None:
                raise FileNotFoundError("no image found for this bill id")
            result = read_fn(path.read_bytes(), path.name, use_cache=use_cache)
            cell = to_cell(result.level1)
            answers: dict[str, str] = {}
            for q in dict.fromkeys(questions[bill_id]):
                text = (answer_fn(result, q, use_cache=use_cache).text or "").strip()
                answers[q] = text or FILLER_ANSWER
            fs = _fields(result, "field_status") or {}
            val = _fields(result, "validation") or []
            outcome = BillOutcome(
                bill_id, True, time.monotonic() - start,
                uncertain=sorted(k for k, v in fs.items() if v in ("uncertain", "missing")),
                failed_checks=[str(v.get("name") or v.get("message") or v) if isinstance(v, dict) else str(v)
                               for v in val if not (isinstance(v, dict) and v.get("ok", False))],
            )
        except Exception as e:  # each bill is isolated
            cell = to_cell(empty_level1())
            answers = {q: FILLER_ANSWER for q in questions[bill_id]}
            outcome = BillOutcome(bill_id, False, time.monotonic() - start, error=f"{type(e).__name__}: {e}")
        if progress:
            progress(step, f"Done {bill_id}", 1.0)
        return cell, answers, outcome

    with ThreadPoolExecutor(max_workers=max(1, max_workers)) as ex:
        done = list(ex.map(process, ids))
    by_id = dict(zip(ids, done))

    out1 = [t1[0]] + [[r[0], by_id[r[0]][0]] for r in t1[1:] if r]
    out2 = [t2[0]] + [[r[0], r[1], r[2], by_id[r[0]][1][r[2]]] for r in t2[1:] if r]
    l1_path, l2_path, rep_path = out_dir / "level1.csv", out_dir / "level2.csv", out_dir / "run_report.md"
    _write_csv(l1_path, out1)
    _write_csv(l2_path, out2)
    outcomes = [by_id[i][2] for i in ids]
    rep_path.write_text(_report_md(outcomes), encoding="utf-8")
    return BatchReport(outcomes, l1_path, l2_path, rep_path)


def _report_md(outcomes: list[BillOutcome]) -> str:
    lines = ["# Batch run report", "", f"Bills: {len(outcomes)}, failed: {sum(not o.ok for o in outcomes)}", "",
             "| Bill | Status | Seconds | Uncertain fields | Failed checks |", "|---|---|---|---|---|"]
    for o in outcomes:
        status = "ok" if o.ok else f"FAILED ({o.error})"
        lines.append(f"| {o.bill_id} | {status} | {o.seconds:.1f} | {', '.join(o.uncertain) or '-'} | "
                     f"{'; '.join(o.failed_checks) or '-'} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m billdecoder.batch")
    ap.add_argument("--bills", required=True, type=Path)
    ap.add_argument("--templates", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--no-cache", action="store_true")
    a = ap.parse_args(argv)

    def show(step: str, msg: str, frac: float) -> None:
        print(f"[{step}] {msg}", flush=True)

    rep = run_batch(a.bills, a.templates, a.out, use_cache=not a.no_cache, progress=show)
    print(f"Wrote {rep.level1_path}, {rep.level2_path}, {rep.report_path}")
    if rep.failed:
        print(f"FAILED bills: {', '.join(rep.failed)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
