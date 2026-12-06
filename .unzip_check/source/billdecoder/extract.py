"""One extraction call per reader, plus parallel candidate readers."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from pydantic import ValidationError

from billdecoder import imaging, prompts
from billdecoder.config import ModelSpec, Settings
from billdecoder.errors import BillDecoderError, ModelError, NotAnElectricityBill
from billdecoder.imaging import PreparedImage
from billdecoder.schema import ExtendedBill, ExtractionWire, extraction_json_schema

IMAGE_LABELS = ("Image 1 = the full bill. Images 2-4 = zoomed top, middle and bottom parts of the same "
                "bill (they overlap).")
PROVIDER_FILES = ["providers/ke", "providers/lesco", "providers/iesco"]


def build_prompt(task_file: str = "extract", extra: str = "") -> str:
    parts = [prompts.load(task_file)] + [prompts.load(p) for p in PROVIDER_FILES]
    text = "\n\n".join(parts)
    return text + (("\n\n" + extra) if extra else "")


def tiles_for(prepared: PreparedImage) -> list[bytes]:
    return imaging.zoom_tiles(prepared)


def parse_response(data: dict) -> ExtendedBill:
    return ExtractionWire.model_validate(data).to_extended()


def extract_once(prepared: PreparedImage, spec: ModelSpec, run_index: int, *, client,
                 settings: Settings | None = None) -> ExtendedBill:
    images = [prepared.png_bytes, *tiles_for(prepared)]
    base = build_prompt()
    files = ["extract.md", *[f"{p}.md" for p in PROVIDER_FILES]]
    schema = extraction_json_schema()
    prompt = base
    last_err: ValidationError | None = None
    for attempt in range(2):
        data = client.generate_json(task="extract", prompt=prompt, images=images, json_schema=schema,
                                    spec=spec, run_index=run_index, prompt_files=files)
        try:
            return parse_response(data)
        except ValidationError as e:
            last_err = e
            prompt = (base + "\n\nYour previous answer failed schema validation. Fix these problems and "
                      f"answer again with valid JSON only:\n{str(e)[:1500]}")
    raise ModelError(f"Extraction response failed validation twice: {str(last_err)[:500]}")


def reader_plan(settings: Settings) -> list[tuple[ModelSpec, int]]:
    """(spec, run_index) per reader. Two providers: A and B. One provider: same model N times."""
    a, b = settings.extractor_a, settings.extractor_b
    fake = settings.llm_backend == "fake"
    a_ok = fake or settings.has_key(a.provider)
    b_ok = fake or settings.has_key(b.provider)
    if a_ok and b_ok and a != b:
        return [(a, 0), (b, 0)]
    spec = a if a_ok else b
    return [(spec, i) for i in range(settings.self_consistency_runs)]


def extract_candidates(prepared: PreparedImage, *, client, settings: Settings) -> list[ExtendedBill]:
    plan = reader_plan(settings)

    def run(item: tuple[ModelSpec, int]):
        spec, idx = item
        try:
            return extract_once(prepared, spec, idx, client=client, settings=settings)
        except BillDecoderError as e:
            return e

    with ThreadPoolExecutor(max_workers=len(plan)) as ex:
        results = list(ex.map(run, plan))
    good = [r for r in results if isinstance(r, ExtendedBill)]
    if not good:
        raise next(r for r in results if isinstance(r, BillDecoderError))
    if all(not b.is_electricity_bill for b in good):
        raise NotAnElectricityBill("All readers said this is not an electricity bill")
    return good
