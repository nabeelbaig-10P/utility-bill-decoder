"""Public API used by the UI and the CLIs: read_bill, answer_question, run_batch."""
from __future__ import annotations

import dataclasses
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable

from pydantic import ValidationError

from billdecoder import consensus, extract, imaging, level1, materialize, prompts, validate
from billdecoder.config import Settings, load_settings
from billdecoder.errors import BillDecoderError, ModelError
from billdecoder.schema import Answer, BillResult, ExtendedBill, ExtractionWire, extraction_json_schema

Progress = Callable[[str, str, float], None]

_FIELD_HELP = {
    "charges": "the whole list of line items in the charges section (type and amount of every line)",
    "taxes": "the whole list of line items in the taxes / government section (type and amount of every line)",
    "history": "the whole usage / billing history, oldest to newest",
}


def _noop(*_a) -> None:
    return None


def _make_client(settings: Settings, use_cache: bool):
    from billdecoder.llm import build_client
    return build_client(settings, use_cache=use_cache)


def _reread(prepared, fields: list[str], settings: Settings, client) -> list[ExtendedBill]:
    """Blind focused re-read of the disputed fields by every reader. Earlier candidates are never shown."""
    listing = "\n".join(f"- {f}: {_FIELD_HELP.get(f, 'as described in the field guide')}" for f in fields)
    prompt = (prompts.load("reread").rstrip() + "\n" + listing +
              "\n\n---\nReference: full rules, field guide and layout hints\n\n" + extract.build_prompt("extract"))
    images = [prepared.png_bytes, *extract.tiles_for(prepared)]
    schema = extraction_json_schema()
    plan = extract.reader_plan(settings)
    # one re-read per distinct model (not per self-consistency run) plus extra runs when only one model exists
    def run(item):
        spec, idx = item
        try:
            data = client.generate_json(task="reread", prompt=prompt, images=images, json_schema=schema,
                                        spec=spec, run_index=idx, prompt_files=["reread.md", "extract.md"])
            bill = extract.parse_response(data)
            return materialize.materialize(bill)[0]
        except (BillDecoderError, ValidationError):
            return None

    with ThreadPoolExecutor(max_workers=len(plan)) as ex:
        return [b for b in ex.map(run, plan) if b is not None]


def read_bill(image_bytes: bytes, filename: str, *, use_cache: bool = True,
              progress: Progress | None = None, client=None, settings: Settings | None = None) -> BillResult:
    progress = progress or _noop
    settings = settings or load_settings()
    t0 = time.monotonic()
    timings: dict[str, float] = {}
    try:
        progress("opening", "Opening your photo", 0.05)
        prepared = imaging.prepare(image_bytes, filename)
        client = client or _make_client(settings, use_cache)
        progress("reading", "Reading your bill", 0.15)
        t = time.monotonic()
        raw_candidates = extract.extract_candidates(prepared, client=client, settings=settings)
        timings["extract_s"] = round(time.monotonic() - t, 2)
        warnings: list[str] = []
        candidates: list[ExtendedBill] = []
        for c in raw_candidates:
            mat, w = materialize.materialize(c)
            candidates.append(mat)
            warnings += w
        progress("double_checking", "Double-checking the numbers", 0.6)
        rereading = {"used": False}

        def reread_fn(fields: list[str]) -> list[ExtendedBill]:
            rereading["used"] = True
            progress("rereading", "Looking closer at a few numbers", 0.75)
            return _reread(prepared, fields, settings, client)

        merged = consensus.merge(candidates, check_fn=validate.run_checks, reread_fn=reread_fn)
        bill = merged.bill
        progress("finishing", "Finishing up", 0.95)
        checks = [dataclasses.asdict(c) for c in validate.run_checks(bill)]
        timings["total_s"] = round(time.monotonic() - t0, 2)
        return BillResult(
            extended=bill, level1=level1.project(bill), field_status=dict(merged.field_status),
            validation=checks, warnings=warnings + list(merged.notes),
            models_used=sorted({str(s) for s, _ in extract.reader_plan(settings)}),
            timings=timings, cache_hits=0, image_sha=prepared.sha256)
    except BillDecoderError:
        raise
    except Exception as e:  # never leak raw exceptions to callers
        raise ModelError(f"Unexpected error while reading the bill: {type(e).__name__}: {e}") from e


def read_bill_pages(pages: list[tuple[bytes, str]], *, use_cache: bool = True,
                    progress: Progress | None = None, client=None,
                    settings: Settings | None = None) -> BillResult:
    """Read every page of one bill with read_bill, then merge (see pages.merge_pages)."""
    from billdecoder import pages as pages_mod
    if not pages:
        raise ModelError("No pages were given.")
    progress = progress or _noop
    settings = settings or load_settings()
    n = len(pages)
    if n == 1:
        return read_bill(pages[0][0], pages[0][1], use_cache=use_cache, progress=progress,
                         client=client, settings=settings)
    results: list[BillResult] = []
    errors: list[BillDecoderError] = []
    for i, (data, name) in enumerate(pages):
        def page_progress(key: str, msg: str, frac: float, _i: int = i) -> None:
            progress(key, msg, round((_i + frac) / n * 0.95, 4))
        try:
            results.append(read_bill(data, name, use_cache=use_cache, progress=page_progress,
                                     client=client, settings=settings))
        except BillDecoderError as e:
            errors.append(e)
    if not results:
        raise errors[0]
    merged = pages_mod.merge_pages(results)
    progress("finishing", "Finishing up", 1.0)
    return merged


def answer_question(result: BillResult, question: str, *, use_cache: bool = True) -> Answer:
    from billdecoder.qa import router  # imported lazily: qa package is built separately
    return router.answer(result, question, use_cache=use_cache)


def run_batch(bills_dir: Path, templates_dir: Path, out_dir: Path, *, use_cache: bool = True,
              progress: Progress | None = None):
    from billdecoder import batch
    return batch.run_batch(bills_dir, templates_dir, out_dir, read_fn=read_bill, answer_fn=answer_question,
                           use_cache=use_cache, progress=progress)
