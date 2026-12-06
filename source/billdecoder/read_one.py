"""`python -m billdecoder.read_one <image>`: print Level 1 JSON, field statuses and failed checks."""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from billdecoder import level1
from billdecoder.errors import BillDecoderError
from billdecoder.schema import BillResult


def format_result(r: BillResult) -> str:
    lines = [level1.to_csv_cell(r.level1), ""]
    lines.append("Field status:")
    for k, v in r.field_status.items():
        lines.append(f"  {k}: {v}")
    failed = [c for c in r.validation if c.get("passed") is False]
    lines.append(f"\nChecks: {sum(1 for c in r.validation if c.get('passed'))} passed, {len(failed)} failed, "
                 f"{sum(1 for c in r.validation if c.get('passed') is None)} skipped")
    for c in failed:
        lines.append(f"  FAILED {c['name']}: {c['detail']}")
    for w in r.warnings:
        lines.append(f"  warning: {w}")
    lines.append(f"Models: {', '.join(r.models_used)}  Timings: {json.dumps(r.timings)}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="billdecoder.read_one")
    ap.add_argument("image")
    ap.add_argument("--no-cache", action="store_true")
    args = ap.parse_args(argv)
    from billdecoder.pipeline import read_bill
    path = Path(args.image)
    t = time.monotonic()
    try:
        r = read_bill(path.read_bytes(), path.name, use_cache=not args.no_cache,
                      progress=lambda k, m, f: print(f"[{f:4.0%}] {m}", file=sys.stderr))
    except BillDecoderError as e:
        print(f"ERROR: {e.user_message}\n  detail: {e.tech_detail}", file=sys.stderr)
        return 1
    print(format_result(r))
    print(f"Total time: {time.monotonic() - t:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
