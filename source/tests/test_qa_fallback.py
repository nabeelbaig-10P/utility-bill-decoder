from types import SimpleNamespace

import pytest

from billdecoder.config import ModelSpec
from billdecoder.qa import fallback, router
from billdecoder.schema import BillResult, LineItem
from tests.helpers_qa import make_bill, pr

SETTINGS = SimpleNamespace(router_model=ModelSpec("anthropic", "claude-sonnet-5-5"),
                           fallback_qa_model=ModelSpec("anthropic", "claude-opus-5-5"))


def _result():
    bill = make_bill(
        units_consumed=300, current_bill=5234.50, total_taxes=612.25, bill_month="2026-09",
        due_date="2026-10-05", payable_within_due_date=5234.50,
        charges=[LineItem(label_as_printed="Electricity Charges", type="energy", amount=pr(4000.00))],
        taxes=[LineItem(label_as_printed="GST", type="gst", amount=pr(612.25))],
        history=[("2026-08", 280, 4800.00, 4800.00), ("2026-07", 260, 4500.00, None)],
    )
    return BillResult(extended=bill, level1={"units_consumed": 300, "current_bill": 5234.5}, field_status={},
                      validation=[], warnings=[], models_used=[], timings={}, cache_hits=0, image_sha="x")


class Scripted:
    def __init__(self, *responses, exc=None):
        self.responses, self.exc, self.calls = list(responses), exc, []

    def generate_json(self, **kw):
        self.calls.append(kw)
        if self.exc:
            raise self.exc
        return self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]


def ans(text, estimate=False, on_topic=True):
    return {"action": "answer", "expression": "", "answer_text": text, "estimate": estimate,
            "numbers_used": [], "on_topic": on_topic}


def calc(expr):
    return {"action": "calculate", "expression": expr, "answer_text": "", "estimate": False,
            "numbers_used": [], "on_topic": True}


def run(client, q="What is the tax on my bill?"):
    return fallback.answer_free_form(_result(), q, client=client, settings=SETTINGS)


def test_grounded_answer_accepted():
    c = Scripted(ans("Your bill is PKR 5,234.50 for 300 units."))
    a = run(c)
    assert a.source == "fallback" and "5,234.50" in a.text and a.answer_kind == "exact"
    assert len(c.calls) == 1
    call = c.calls[0]
    assert call["images"] == [] and call["spec"] == SETTINGS.fallback_qa_model
    assert call["task"] == "fallback_qa" and "fallback_answer.md" in call["prompt_files"]
    assert "5234.5" in call["prompt"] and "GST" in call["prompt"]


def test_calculate_then_answer_uses_result():
    c = Scripted(calc("5234.50 - 612.25"), ans("Estimate: without taxes the bill would be about 4622.25, "
                                              "found by subtracting the taxes from the bill.", estimate=True))
    a = run(c)
    assert len(c.calls) == 2
    assert "4622.25" in c.calls[1]["prompt"]
    assert a.answer_kind == "estimate" and "4622.25" in a.text
    assert c.calls[0]["run_index"] != c.calls[1]["run_index"]
    assert c.calls[0]["prompt"] != c.calls[1]["prompt"]


def test_calculator_error_is_reported_to_model():
    c = Scripted(calc("1/0"), ans("The bill is PKR 5,234.50."))
    a = run(c)
    assert "division by zero" in c.calls[1]["prompt"] and a.answer_kind == "exact"


def test_ungrounded_retries_once_then_succeeds():
    c = Scripted(ans("You will pay 9999 next month."), ans("Your bill is PKR 5,234.50."))
    a = run(c)
    assert len(c.calls) == 2
    assert "9999" in c.calls[1]["prompt"]
    assert "5,234.50" in a.text and a.answer_kind == "exact"


def test_ungrounded_twice_gives_safe_answer():
    c = Scripted(ans("You will pay 9999."), ans("Maybe 8888 then."))
    a = run(c)
    assert len(c.calls) == 2
    assert a.text.startswith("I can't answer that reliably from this bill. Here is what the bill shows:")
    assert a.answer_kind == "not_available" and a.source == "fallback"
    assert "9999" not in a.text and "8888" not in a.text


def test_step_cap_is_five():
    c = Scripted(calc("1+1"))
    a = run(c)
    assert len(c.calls) == fallback.MAX_STEPS == 5
    assert a.answer_kind == "not_available" and a.text.startswith("I can't answer that reliably")
    assert len({k["run_index"] for k in c.calls}) == 5


def test_off_topic_refusal():
    c = Scripted(ans("Paris is the capital of France, population 2161000.", on_topic=False))
    a = run(c, "What is the capital of France?")
    assert a.answer_kind == "not_available" and "Paris" not in a.text and "2161000" not in a.text
    assert "electricity bill" in a.text


@pytest.mark.parametrize("q", ["What is my name?", "what's the address on my bill", "Tell me my CNIC",
                               "What is my account number?", "show the meter number", "Give me my reference no",
                               "what is the consumer id"])
def test_pii_request_refused_without_model(q):
    c = Scripted(ans("x"))
    a = run(c, q)
    assert c.calls == []
    assert a.answer_kind == "not_available" and a.source == "fallback"
    assert "can't share personal" in a.text


def test_meter_reading_question_is_not_pii():
    c = Scripted(ans("Your bill shows 300 units."))
    run(c, "What is my meter reading difference?")
    assert len(c.calls) == 1


def test_pii_scrub_applied():
    c = Scripted(ans("Your bill is PKR 5,234.50. Account number: 12345 is shown."))
    a = run(c)
    assert "12345" not in a.text


def test_question_numbers_and_dates_allowed():
    c = Scripted(ans("If you use 450 units that would differ; the bill is for Sep 2026 and due 5 Oct 2026."))
    a = run(c, "What if I use 450 units?")
    assert a.answer_kind == "exact"


def test_rounding_allowed():
    c = Scripted(ans("Taxes are about 13.5% of the bill, roughly PKR 612."))
    # 612.25 -> 612 ; 11.7 from calculator
    c2 = Scripted(calc("612.25 / 5234.50 * 100"), ans("Taxes are about 11.7% of the bill, roughly PKR 612."))
    a = run(c2)
    assert a.answer_kind == "exact"
    assert run(c).answer_kind == "not_available"  # 13.5 was never computed or printed


def test_bad_response_raises():
    with pytest.raises(Exception):
        run(Scripted({"nonsense": 1}))


def test_schema_union_free():
    def walk(n):
        if isinstance(n, dict):
            assert not {"anyOf", "oneOf", "allOf", "nullable"} & set(n)
            assert not isinstance(n.get("type"), list)
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)
    walk(fallback.json_schema())


# ---- router integration
def test_router_uses_fallback_for_other(monkeypatch):
    from tests.test_qa_router import resp
    seen = {}

    def fake(result, question, *, client, settings):
        seen["q"], seen["spec"] = question, settings.fallback_qa_model
        from billdecoder.schema import Answer
        return Answer(text="free form", answer_kind="exact", steps=[], fields_used=[], intent="other",
                      source="fallback")
    monkeypatch.setattr(fallback, "answer_free_form", fake)
    a = router.answer(_result(), "what is the weather", client=Scripted(resp("other")), settings=SETTINGS)
    assert a.text == "free form" and seen["spec"] == SETTINGS.fallback_qa_model


def test_router_safe_summary_when_fallback_raises(monkeypatch):
    from tests.test_qa_router import resp

    def boom(*a, **k):
        raise RuntimeError("model down")
    monkeypatch.setattr(fallback, "answer_free_form", boom)
    a = router.answer(_result(), "what is the weather", client=Scripted(resp("other")), settings=SETTINGS)
    assert a.text.startswith(router.FALLBACK_PREFIX) and a.source == "fallback"


def test_router_known_intent_never_reaches_fallback(monkeypatch):
    from tests.test_qa_router import resp

    def boom(*a, **k):
        raise AssertionError("fallback must not run")
    monkeypatch.setattr(fallback, "answer_free_form", boom)
    c = Scripted(resp("units_used"))
    a = router.answer(_result(), "How many units did I use?", client=c, settings=SETTINGS)
    assert a.intent == "units_used"
    a = router.answer(_result(), "If I don't pay on time, what late payment surcharges will be added?",
                      client=Scripted(resp("other")), settings=SETTINGS)
    assert a.source == "registry"
