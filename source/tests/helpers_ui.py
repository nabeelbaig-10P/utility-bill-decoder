"""UI test fixtures: a BillResult built from a draft golden, plus injection helpers."""
from __future__ import annotations

import io
from pathlib import Path

from PIL import Image

from billdecoder import level1, materialize, validate
from billdecoder.consensus import LEVEL1_FIELDS
from billdecoder.schema import BillResult
from tests.helpers import GOLDEN_DIR, bill_from_golden

SAMPLE_GOLDEN = "KESC_0008"


def make_result(stem: str = SAMPLE_GOLDEN, *, status: str = "agreed", overrides: dict[str, str] | None = None,
                null_fields: tuple[str, ...] = (), sha: str = "f" * 64) -> BillResult:
    bill, _ = materialize.materialize(bill_from_golden(Path(GOLDEN_DIR) / f"{stem}.json"))
    l1 = level1.project(bill)
    for k in null_fields:
        l1[k] = None
    fs = {f: status for f in LEVEL1_FIELDS}
    fs.update(overrides or {})
    checks = [{"name": c.name, "passed": c.passed, "detail": c.detail, "fields": c.fields}
              for c in validate.run_checks(bill)]
    return BillResult(extended=bill, level1=l1, field_status=fs, validation=checks, warnings=[],
                      models_used=["fake"], timings={}, cache_hits=0, image_sha=sha)


def png_bytes(size: tuple[int, int] = (60, 40)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, "white").save(buf, "PNG")
    return buf.getvalue()


def inject(at, result: BillResult | None = None, *, data: bytes | None = None, name: str = "bill.png",
           error: Exception | None = None, sha: str = "f" * 64) -> None:
    """Pretend a bill was uploaded (AppTest cannot upload) and optionally pre-store its result/error."""
    data = data if data is not None else png_bytes()
    at.session_state["uploads"] = {sha: (data, name)}
    at.session_state["results"] = {sha: result} if result is not None else {}
    at.session_state["errors"] = {sha: error} if error is not None else {}
    at.session_state["current_sha"] = sha
