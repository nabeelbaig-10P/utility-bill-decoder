import io

import pytest
from PIL import Image

from billdecoder import pipeline
from billdecoder.config import load_settings
from billdecoder.errors import ImageTooSmall, NotAnElectricityBill
from billdecoder.schema import LEVEL1_KEYS
from tests.test_extract import blank_wire


def png(w=800, h=1200):
    buf = io.BytesIO()
    Image.new("RGB", (w, h), "white").save(buf, "PNG")
    return buf.getvalue()


def good_wire(**over):
    d = blank_wire(provider="KE", tariff="A1-R", sanctioned_load_kw="3", bill_month="Apr-26",
                   reading_date="03-Apr-26", issue_date="07-Apr-2026", due_date="21st Apr 2026",
                   previous_reading="8819", current_reading="8970", units_consumed="151",
                   total_charges="2,860.62", total_taxes="569.62", current_bill="3,430.24",
                   arrears="-0.53", payable_within_due_date="3,430", payable_after_due_date="3,716")
    d["charges"] = [dict(label_as_printed="Fixed", section_as_printed="Bill", type="fixed", amount_raw="2,860.62")]
    d["taxes"] = [dict(label_as_printed="GST", section_as_printed="Taxes", type="gst", amount_raw="569.62")]
    d.update(over)
    return d


class Stub:
    def __init__(self, by_provider):
        self.by_provider = by_provider
        self.calls = []

    def generate_json(self, **kw):
        self.calls.append(kw)
        r = self.by_provider[kw["spec"].provider]
        return r(kw) if callable(r) else r


@pytest.fixture
def settings(monkeypatch):
    monkeypatch.setenv("LLM_BACKEND", "fake")
    return load_settings(env_file=None)


def test_agreeing_readers_give_level1_and_agreed_status(settings):
    stub = Stub({"google": good_wire(), "anthropic": good_wire()})
    steps = []
    r = pipeline.read_bill(png(), "a.png", client=stub, settings=settings,
                           progress=lambda k, m, f: steps.append(k))
    assert list(r.level1) == list(LEVEL1_KEYS)
    assert r.level1["current_bill"] == 3430.24 and r.level1["arrears"] == -0.53
    assert r.level1["issue_date"] == "2026-04-07" and r.level1["bill_month"] == "2026-04"
    assert r.level1["taxes"] == [{"type": "gst", "amount": 569.62}]
    assert r.field_status["current_bill"] == "agreed"
    assert steps[0] == "opening" and steps[-1] == "finishing" and "reading" in steps
    assert "rereading" not in steps
    assert all(c["task"] == "extract" for c in stub.calls)


def test_disagreement_triggers_blind_reread_and_majority(settings):
    def google(kw):
        return good_wire(units_consumed="157") if kw["task"] == "extract" else good_wire()

    stub = Stub({"google": google, "anthropic": good_wire()})
    steps = []
    r = pipeline.read_bill(png(), "a.png", client=stub, settings=settings,
                           progress=lambda k, m, f: steps.append(k))
    # readings 8970-8819 = 151 so the arithmetic check already settles it
    assert r.level1["units_consumed"] == 151
    assert r.field_status["units_consumed"] in ("math_resolved", "reread_resolved")


def test_reread_prompt_is_blind_and_lists_fields(settings):
    def google(kw):
        return good_wire(due_date="22nd Apr 2026") if kw["task"] == "extract" else good_wire()

    stub = Stub({"google": google, "anthropic": good_wire()})
    r = pipeline.read_bill(png(), "a.png", client=stub, settings=settings)
    rereads = [c for c in stub.calls if c["task"] == "reread"]
    assert rereads and len(rereads) == 2
    assert "due_date" in rereads[0]["prompt"]
    assert "22nd Apr 2026" not in rereads[0]["prompt"] and "21st Apr 2026" not in rereads[0]["prompt"]
    assert r.level1["due_date"] == "2026-04-21"
    assert r.field_status["due_date"] == "reread_resolved"


def test_not_a_bill_and_tiny_image_raise_typed_errors(settings):
    stub = Stub({"google": blank_wire(is_electricity_bill=False), "anthropic": blank_wire(is_electricity_bill=False)})
    with pytest.raises(NotAnElectricityBill):
        pipeline.read_bill(png(), "a.png", client=stub, settings=settings)
    with pytest.raises(ImageTooSmall):
        pipeline.read_bill(png(100, 100), "a.png", client=stub, settings=settings)
