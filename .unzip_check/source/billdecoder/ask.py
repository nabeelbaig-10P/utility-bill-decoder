"""`python -m billdecoder.ask <image> "<question>"`: read a bill and answer one question."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from billdecoder.errors import BillDecoderError


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="billdecoder.ask")
    ap.add_argument("image")
    ap.add_argument("question")
    ap.add_argument("--no-cache", action="store_true")
    args = ap.parse_args(argv)
    from billdecoder import pipeline
    path = Path(args.image)
    try:
        result = pipeline.read_bill(path.read_bytes(), path.name, use_cache=not args.no_cache)
        ans = pipeline.answer_question(result, args.question, use_cache=not args.no_cache)
    except BillDecoderError as e:
        print(f"ERROR: {e.user_message}\n  detail: {e.tech_detail}", file=sys.stderr)
        return 1
    print(ans.text)
    print(f"\n[intent={ans.intent} source={ans.source} kind={ans.answer_kind}]", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
