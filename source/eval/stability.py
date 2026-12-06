"""Stability: python -m eval.stability --split train --runs 2 (cache always off)."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from eval.run_eval import HERE, SOURCE, _default_read_fn, _norm, find_image, load_goldens


def compare_runs(runs: list[dict]) -> dict:
    """runs: list of level1 dicts for one set; returns per-field stability fractions."""
    fields = sorted({f for r in runs for f in r})
    per = {f: float(len({repr(_norm(f, r.get(f))) for r in runs}) == 1) for f in fields}
    return {"per_field": per, "overall": sum(per.values()) / len(per) if per else 1.0,
            "unstable": [f for f, v in per.items() if v < 1]}


def run_stability(goldens_dir: Path, bills_dir: Path, *, runs: int = 2, read_fn=None) -> dict:
    read_fn = read_fn or _default_read_fn
    total: dict[str, list[float]] = {}
    per_bill, unstable = {}, []
    for g in load_goldens(goldens_dir):
        bid = g["bill_id"]
        img = find_image(Path(bills_dir), bid)
        if img is None:
            continue
        data = img.read_bytes()
        try:
            outs = [read_fn(data, img.name, use_cache=False).level1 for _ in range(runs)]
        except Exception as e:
            per_bill[bid] = {"error": str(e)}
            continue
        c = compare_runs(outs)
        per_bill[bid] = c
        for f, v in c["per_field"].items():
            total.setdefault(f, []).append(v)
        unstable += [f"{bid}:{f}" for f in c["unstable"]]
    per_field = {f: sum(v) / len(v) for f, v in sorted(total.items())}
    n = sum(len(v) for v in total.values())
    overall = sum(sum(v) for v in total.values()) / n if n else 1.0
    return {"runs": runs, "overall": overall, "per_field": per_field, "per_bill": per_bill, "unstable": unstable}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="eval.stability")
    ap.add_argument("--split", default="train")
    ap.add_argument("--runs", type=int, default=2)
    ap.add_argument("--bills-dir")
    ap.add_argument("--goldens-dir")
    ns = ap.parse_args(argv)
    bills = Path(ns.bills_dir) if ns.bills_dir else SOURCE.parent / ns.split / "bills"
    gold = Path(ns.goldens_dir) if ns.goldens_dir else HERE / "goldens" / ns.split
    rep = run_stability(gold, bills, runs=ns.runs)
    print(f"Stability {rep['overall'] * 100:.1f}% of fields identical across {ns.runs} runs (cache off)")
    for f, v in rep["per_field"].items():
        print(f"  {f}: {v * 100:.0f}%")
    if rep["unstable"]:
        print("UNSTABLE: " + ", ".join(rep["unstable"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
