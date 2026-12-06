"""Accuracy eval: python -m eval.run_eval --split train [--no-cache] [--bills-dir DIR] [--goldens-dir DIR]."""
from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent
REPORTS = HERE / "reports"
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp")
CONFIDENT = ("agreed", "math_resolved", "reread_resolved")
LIST_FIELDS = ("charges", "taxes")


@dataclass
class FieldResult:
    bill: str
    field: str
    correct: bool
    expected: Any
    got: Any
    status: str | None


def provider_of(bill_id: str) -> str:
    p = bill_id.split("_")[0].upper()
    return "KE" if p == "KESC" else p


def _norm_scalar(v: Any) -> Any:
    if v is None or isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        s = v.strip()
        try:
            return float(s.replace(",", ""))
        except ValueError:
            return " ".join(s.lower().split())
    return v


def _norm_list(v: Any) -> list | None:
    if v is None:
        return None
    return sorted((str(i.get("type")), _norm_scalar(i.get("amount"))) for i in v)


def _norm(field: str, v: Any) -> Any:
    return _norm_list(v) if field in LIST_FIELDS and (v is None or isinstance(v, list)) else _norm_scalar(v)


def score_bill(golden_level1: dict, got_level1: dict, field_status: dict, bill: str = "") -> list[FieldResult]:
    out = []
    for f, exp in golden_level1.items():
        got = got_level1.get(f)
        out.append(FieldResult(bill, f, _norm(f, exp) == _norm(f, got), exp, got, (field_status or {}).get(f)))
    return out


def _acc(rs: list[FieldResult]) -> float | None:
    return sum(r.correct for r in rs) / len(rs) if rs else None


def _group(rs: list[FieldResult], key: Callable[[FieldResult], str]) -> dict[str, float]:
    g: dict[str, list[FieldResult]] = {}
    for r in rs:
        g.setdefault(key(r), []).append(r)
    return {k: _acc(v) for k, v in sorted(g.items())}


def aggregate(rs: list[FieldResult]) -> dict:
    conf = [r for r in rs if r.status in CONFIDENT]
    unc = [r for r in rs if r.status == "uncertain"]
    return {
        "total": len(rs), "overall": _acc(rs) or 0.0,
        "per_field": _group(rs, lambda r: r.field),
        "per_bill": _group(rs, lambda r: r.bill),
        "per_provider": _group(rs, lambda r: provider_of(r.bill)),
        "uncertain_count": len(unc),
        "calibration": {"confident": {"n": len(conf), "accuracy": _acc(conf)},
                        "uncertain": {"n": len(unc), "accuracy": _acc(unc)}},
        "mismatches": [asdict(r) for r in rs if not r.correct],
    }


def _default_read_fn(image_bytes: bytes, filename: str, *, use_cache: bool = True):
    from billdecoder.pipeline import read_bill
    return read_bill(image_bytes, filename, use_cache=use_cache)


def find_image(bills_dir: Path, bill_id: str) -> Path | None:
    for ext in IMAGE_EXT:
        for p in (bills_dir / f"{bill_id}{ext}", bills_dir / f"{bill_id}{ext.upper()}"):
            if p.exists():
                return p
    return None


def load_goldens(goldens_dir: Path) -> list[dict]:
    return [json.loads(p.read_text()) for p in sorted(Path(goldens_dir).glob("*.json"))]


def evaluate(goldens_dir: Path, bills_dir: Path, *, use_cache: bool = True, read_fn=None, workers: int = 4) -> dict:
    read_fn = read_fn or _default_read_fn
    goldens = load_goldens(goldens_dir)
    errors: dict[str, str] = {}

    def one(g: dict) -> list[FieldResult]:
        bid = g["bill_id"]
        try:
            img = find_image(Path(bills_dir), bid)
            if img is None:
                raise FileNotFoundError(f"no image for {bid} in {bills_dir}")
            res = read_fn(img.read_bytes(), img.name, use_cache=use_cache)
            return score_bill(g["level1"], res.level1, res.field_status, bid)
        except Exception as e:  # a failed read counts every field wrong
            errors[bid] = str(e)
            return [FieldResult(bid, f, False, v, None, None) for f, v in g["level1"].items()]

    with ThreadPoolExecutor(max_workers=max(1, min(4, workers))) as ex:
        rs = [r for part in ex.map(one, goldens) for r in part]
    return {"bills": [g["bill_id"] for g in goldens],
            "unverified": [g["bill_id"] for g in goldens if g.get("_verified") is False],
            "errors": errors, "use_cache": use_cache, "aggregate": aggregate(rs)}


def _pct(x: float | None) -> str:
    return "n/a" if x is None else f"{x * 100:.1f}%"


def render_markdown(rep: dict, split: str) -> str:
    a = rep["aggregate"]
    L = [f"# Eval report: {split}", ""]
    if rep["unverified"]:
        L += [f"**UNVERIFIED goldens ({len(rep['unverified'])}): {', '.join(rep['unverified'])}**. "
              "Accuracy against these is provisional.", ""]
    L += [f"Overall field accuracy: **{_pct(a['overall'])}** ({a['total']} fields, cache {'on' if rep['use_cache'] else 'off'})",
          f"Uncertain fields: {a['uncertain_count']}", ""]
    L += ["## Per provider"] + [f"- {k}: {_pct(v)}" for k, v in a["per_provider"].items()]
    L += ["", "## Per bill"] + [f"- {k}: {_pct(v)}" for k, v in a["per_bill"].items()]
    L += ["", "## Per field"] + [f"- {k}: {_pct(v)}" for k, v in a["per_field"].items()]
    c = a["calibration"]
    L += ["", "## Calibration",
          f"- agreed/math/reread: n={c['confident']['n']}, accuracy {_pct(c['confident']['accuracy'])}",
          f"- uncertain: n={c['uncertain']['n']}, accuracy {_pct(c['uncertain']['accuracy'])}"]
    if rep["errors"]:
        L += ["", "## Read errors"] + [f"- {k}: {v}" for k, v in rep["errors"].items()]
    L += ["", "## Mismatches", "", "| bill | field | expected | got | status |", "|---|---|---|---|---|"]
    for m in a["mismatches"]:
        L.append(f"| {m['bill']} | {m['field']} | `{json.dumps(m['expected'])}` | `{json.dumps(m['got'])}` | {m['status']} |")
    return "\n".join(L) + "\n"


def write_report(rep: dict, split: str, out_dir: Path = REPORTS) -> tuple[Path, Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{datetime.now():%Y%m%d-%H%M%S}_{split}"
    md, js = out_dir / f"{stem}.md", out_dir / f"{stem}.json"
    md.write_text(render_markdown(rep, split))
    js.write_text(json.dumps({"split": split, **rep}, indent=1, default=str))
    return md, js


def latest_accuracy(split: str, reports_dir: Path = REPORTS) -> float | None:
    files = sorted(Path(reports_dir).glob(f"*_{split}.json"))
    if not files:
        return None
    return json.loads(files[-1].read_text())["aggregate"]["overall"]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="eval.run_eval")
    ap.add_argument("--split", default="train")
    ap.add_argument("--no-cache", action="store_true")
    ap.add_argument("--bills-dir")
    ap.add_argument("--goldens-dir")
    ns = ap.parse_args(argv)
    bills = Path(ns.bills_dir) if ns.bills_dir else SOURCE.parent / ns.split / "bills"
    gold = Path(ns.goldens_dir) if ns.goldens_dir else HERE / "goldens" / ns.split
    t0 = time.monotonic()
    rep = evaluate(gold, bills, use_cache=not ns.no_cache)
    md, _ = write_report(rep, ns.split)
    a = rep["aggregate"]
    print(f"Accuracy {_pct(a['overall'])} over {len(rep['bills'])} bills, {a['total']} fields; "
          f"{a['uncertain_count']} uncertain; {len(a['mismatches'])} mismatches; {len(rep['errors'])} read errors; "
          f"{time.monotonic() - t0:.0f}s")
    if rep["unverified"]:
        print(f"UNVERIFIED goldens: {', '.join(rep['unverified'])}")
    print(f"Report: {md}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
