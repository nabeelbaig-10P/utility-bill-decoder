from helpers_qa import make_bill

from billdecoder.facts import compute
from billdecoder.qa.handlers import HANDLERS, Intent
from billdecoder.qa.templates import render


def _bill():
    return make_bill(bill_month="2026-04", units_consumed=100, current_bill=2500.0, tariff="A1-R")


def test_savings_accepts_units_param_as_given_by_the_router():
    bill = _bill()
    data = HANDLERS[Intent.estimate_savings](bill, compute(bill), {"units": 50})
    assert data.answer_kind == "estimate"
    text = render(Intent.estimate_savings, data, bill)
    assert text.startswith("Estimate:") and "50" in text and "1,250" in text


def test_savings_still_accepts_percent_and_units_reduction():
    bill = _bill()
    f = compute(bill)
    assert HANDLERS[Intent.estimate_savings](bill, f, {"percent": 10}).answer_kind == "estimate"
    assert HANDLERS[Intent.estimate_savings](bill, f, {"units_reduction": 5}).answer_kind == "estimate"
    assert HANDLERS[Intent.estimate_savings](bill, f, {}).answer_kind == "not_available"
