from types import SimpleNamespace

import pytest

from billdecoder import pipeline
from billdecoder.config import ModelSpec
from billdecoder.qa import router
from billdecoder.qa.registry import load_registry, normalize_question
from billdecoder.schema import BillResult
from tests.helpers_qa import bill_from_golden, golden_paths

SETTINGS = SimpleNamespace(router_model=ModelSpec("anthropic", "claude-sonnet-5-5"))

TEMPLATE_Q = [
    ("Is this a net-metered (solar) connection or a standard connection? How did you tell?", "net_metering_check"),
    ("Which month in the last 12 months had the highest units consumed?", "history_extremes"),
    ("How much fuel adjustment am I being charged (shown as FPA or FCA on the bill), and for which month?", "fpa_charge"),
    ("If I don't pay on time, what late payment surcharges will be added?", "late_payment"),
    ("Am I consuming more units than in the same month last year?", "compare_same_month_last_year"),
    ("What are my average monthly units consumed, and how does this month compare?", "history_average"),
    ("How many more units do I consume in summer (June-August) than in winter (December-February)?", "summer_vs_winter"),
    ("Looking at the payments for the 12 months shown on the bill, have I been paying every bill?", "payment_history_check"),
    ("Have my units consumed gone up or down over the last 3 months?", "trend_last_3_months"),
    ("Based on the 12 months trend, how many units should I expect to consume next month?", "forecast_next_month"),
    ("If I wanted to spread my electricity cost evenly across the year, how much should I set aside each month?", "annual_budget"),
    ("If I consume the same units as last month, what would my bill be roughly?", "estimate_same_units"),
]


class StubClient:
    def __init__(self, response=None, exc=None):
        self.response, self.exc, self.calls = response, exc, []

    def generate_json(self, **kw):
        self.calls.append(kw)
        if self.exc:
            raise self.exc
        return self.response


def resp(intent, conf=0.9, **p):
    base = {"intent": intent, "confidence": conf, "threshold": -1, "direction": "", "months": -1,
            "units": -1, "label": "", "include_current": "unknown"}
    base.update(p)
    return base


def test_normalize():
    assert normalize_question("  Hello,   WORLD?! ") == "hello world"
    assert normalize_question("don't pay") == "dont pay"


def test_registry_has_all_template_questions():
    reg = load_registry()
    for q, intent in TEMPLATE_Q:
        assert reg[normalize_question(q)][0] == intent


@pytest.mark.parametrize("q,intent", TEMPLATE_Q)
def test_template_routes_via_registry_without_llm(q, intent):
    c = StubClient()
    d = router.route(q, client=c, settings=SETTINGS, use_cache=True)
    assert (d.intent, d.source) == (intent, "registry")
    assert c.calls == []


PARAPHRASES = [
    ("How much do I have to pay this month?", "amount_to_pay", {}),
    ("what is the total amount due", "amount_to_pay", {}),
    ("When is the due date?", "due_date", {}),
    ("How many units did I use?", "units_used", {}),
    ("How much of my bill is taxes?", "tax_total_and_share", {}),
    ("Show me the breakdown of my charges", "charge_breakdown", {}),
    ("What is the GST amount?", "specific_line", {"label": "GST"}),
    ("In how many months did I use over 300 units?", "history_count_threshold", {"threshold": 300, "direction": "above"}),
    ("How many months were under 200 units?", "history_count_threshold", {"threshold": 200, "direction": "below"}),
    ("Compared to last month, did I use more?", "compare_previous_month", {}),
    ("What is my cost per unit?", "cost_per_unit", {}),
    ("What would 500 units cost me?", "estimate_cost_for_units", {"units": 500}),
    ("How much would I save if I used 50 fewer units?", "estimate_savings", {"units": 50}),
    ("What are arrears?", "arrears_explained", {}),
    ("What is my tariff and sanctioned load?", "tariff_and_load_explained", {}),
    ("Summarize my bill", "bill_summary", {}),
    ("Why is my bill so high?", "why_bill_high", {}),
    ("Did I pay my bills last year?", "payment_history_check", {}),
    ("Will I use more next month?", "forecast_next_month", {}),
    ("Is my meter reading consistent?", "meter_reading_check", {}),
]


@pytest.mark.parametrize("q,intent,params", PARAPHRASES)
def test_paraphrases_via_router(q, intent, params):
    c = StubClient(resp(intent, **params))
    d = router.route(q, client=c, settings=SETTINGS, use_cache=True)
    assert d.intent == intent and d.source == "router"
    for k, v in params.items():
        assert d.params[k] == v
    assert len(c.calls) == 1
    call = c.calls[0]
    assert call["task"] == "route" and call["images"] == [] and call["spec"] == SETTINGS.router_model


def test_sentinels_become_none():
    d = router.route("x?", client=StubClient(resp("units_used")), settings=SETTINGS, use_cache=True)
    assert d.params == {}


def test_low_confidence_and_other_and_errors():
    for r in (resp("units_used", 0.4), resp("other", 0.99), resp("not_an_intent", 0.9)):
        d = router.route("blah blah?", client=StubClient(r), settings=SETTINGS, use_cache=True)
        assert d.intent == "other"
    d = router.route("blah?", client=StubClient(exc=RuntimeError("boom")), settings=SETTINGS, use_cache=True)
    assert d.intent == "other"


def _no_unions(node):
    if isinstance(node, dict):
        assert not {"anyOf", "oneOf", "allOf", "nullable"} & set(node)
        assert not isinstance(node.get("type"), list)
        for v in node.values():
            _no_unions(v)
    elif isinstance(node, list):
        for v in node:
            _no_unions(v)


def test_schema_union_free():
    _no_unions(router.route_json_schema())


def _result(path):
    bill = bill_from_golden(path)
    return BillResult(extended=bill, level1={}, field_status={}, validation=[], warnings=[], models_used=[],
                      timings={}, cache_hits=0, image_sha="x")


@pytest.mark.parametrize("path", golden_paths(), ids=lambda p: p.stem)
def test_answer_all_template_questions(path):
    res = _result(path)
    c = StubClient()
    for q, intent in TEMPLATE_Q:
        a = router.answer(res, q, client=c, settings=SETTINGS)
        assert a.intent == intent and a.source == "registry" and a.text.strip()
    assert c.calls == []


def test_answer_other_is_honest_and_never_raises():
    res = _result(golden_paths()[0])
    a = router.answer(res, "what's the weather", client=StubClient(resp("other")), settings=SETTINGS)
    assert a.source == "fallback" and a.intent == "other"
    assert a.text.startswith("I can't answer that exactly from this bill's printed numbers.")
    a = router.answer(res, "", client=StubClient(exc=RuntimeError("x")), settings=SETTINGS)
    assert a.text.strip()


def test_answer_scrubs_pii():
    res = _result(golden_paths()[0])
    a = router.answer(res, TEMPLATE_Q[0][0], client=StubClient(), settings=SETTINGS)
    assert "@" not in a.text


def test_pipeline_answer_question_delegates(monkeypatch):
    seen = {}
    monkeypatch.setattr(router, "answer", lambda r, q, **kw: seen.setdefault("kw", kw) or "ok")
    pipeline.answer_question(_result(golden_paths()[0]), "q", use_cache=False)
    assert seen["kw"]["use_cache"] is False
