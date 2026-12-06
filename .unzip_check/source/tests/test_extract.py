import io

import pytest
from PIL import Image

from billdecoder import extract, imaging
from billdecoder.config import load_settings
from billdecoder.errors import ModelError, NotAnElectricityBill
from billdecoder.schema import ExtendedBill, extraction_json_schema


def blank_wire(**over):
    props = extraction_json_schema()["properties"]
    d = {}
    for k, p in props.items():
        t = p.get("type")
        d[k] = [] if t == "array" else False if t == "boolean" else (p["enum"][0] if "enum" in p else "")
    d.update(provider="KE", is_electricity_bill=True, image_quality="good")
    d.update(over)
    return d


class StubClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def generate_json(self, **kw):
        self.calls.append(kw)
        r = self.responses[min(len(self.calls) - 1, len(self.responses) - 1)]
        if isinstance(r, Exception):
            raise r
        return r


@pytest.fixture
def prepared():
    buf = io.BytesIO()
    Image.new("RGB", (800, 1200), "white").save(buf, "PNG")
    return imaging.prepare(buf.getvalue(), "x.png")


@pytest.fixture
def settings(monkeypatch):
    monkeypatch.setenv("LLM_BACKEND", "fake")
    monkeypatch.setenv("SELF_CONSISTENCY_RUNS", "3")
    return load_settings(env_file=None)


def test_extract_once_sends_full_image_plus_three_tiles_and_labels(prepared, settings):
    c = StubClient([blank_wire(tariff="A1-R")])
    bill = extract.extract_once(prepared, settings.extractor_a, 0, client=c, settings=settings)
    assert isinstance(bill, ExtendedBill) and bill.tariff.raw == "A1-R"
    call = c.calls[0]
    assert len(call["images"]) == 4 and call["images"][0] == prepared.png_bytes
    assert "Image 1 = the full bill" in call["prompt"] and "zoomed" in call["prompt"]
    assert call["task"] == "extract" and call["run_index"] == 0
    assert call["json_schema"] == extraction_json_schema()
    for hint in ("K-Electric", "LESCO", "IESCO"):
        assert hint in call["prompt"]


def test_schema_failure_retries_once_with_error_attached(prepared, settings):
    bad = blank_wire()
    bad["image_quality"] = "excellent"
    c = StubClient([bad, blank_wire()])
    extract.extract_once(prepared, settings.extractor_a, 0, client=c, settings=settings)
    assert len(c.calls) == 2
    assert "validation" in c.calls[1]["prompt"].lower() and c.calls[1]["prompt"] != c.calls[0]["prompt"]


def test_schema_failure_twice_raises_model_error(prepared, settings):
    bad = blank_wire(image_quality="excellent")
    with pytest.raises(ModelError):
        extract.extract_once(prepared, settings.extractor_a, 0, client=StubClient([bad]), settings=settings)


def test_candidates_two_providers_run_a_then_b(prepared, settings):
    c = StubClient([blank_wire()])
    cands = extract.extract_candidates(prepared, client=c, settings=settings)
    assert len(cands) == 2
    assert {(x["spec"].provider) for x in c.calls} == {"google", "anthropic"}


def test_candidates_single_provider_self_consistency(prepared, monkeypatch):
    monkeypatch.setenv("LLM_BACKEND", "live")
    monkeypatch.setenv("GOOGLE_API_KEY", "k")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("SELF_CONSISTENCY_RUNS", "3")
    s = load_settings(env_file=None)
    c = StubClient([blank_wire()])
    cands = extract.extract_candidates(prepared, client=c, settings=s)
    assert len(cands) == 3
    assert sorted(x["run_index"] for x in c.calls) == [0, 1, 2]
    assert {x["spec"].provider for x in c.calls} == {"google"}


def test_not_a_bill_when_all_readers_agree(prepared, settings):
    c = StubClient([blank_wire(is_electricity_bill=False)])
    with pytest.raises(NotAnElectricityBill):
        extract.extract_candidates(prepared, client=c, settings=settings)


def test_one_reader_failing_still_returns_other(prepared, settings):
    c = StubClient([ModelError("boom"), blank_wire()])
    cands = extract.extract_candidates(prepared, client=c, settings=settings)
    assert len(cands) == 1


def test_all_readers_failing_raises(prepared, settings):
    with pytest.raises(ModelError):
        extract.extract_candidates(prepared, client=StubClient([ModelError("boom")]), settings=settings)
