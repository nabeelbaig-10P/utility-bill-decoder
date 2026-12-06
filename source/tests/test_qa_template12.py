import re

import pytest

from billdecoder.facts import compute
from billdecoder.qa.handlers import HANDLERS, AnswerData, Intent
from billdecoder.qa.templates import render
from tests.helpers_qa import bill_from_golden, golden_paths, make_bill

TEMPLATE_INTENTS = [Intent(v) for v in (
    "net_metering_check", "history_extremes", "fpa_charge", "late_payment",
    "compare_same_month_last_year", "history_average", "summer_vs_winter", "payment_history_check",
    "trend_last_3_months", "forecast_next_month", "annual_budget", "estimate_same_units")]


def G(stem):
    return bill_from_golden(next(p for p in golden_paths() if p.stem == stem))


def ask(intent, bill, params=None):
    data = HANDLERS[Intent(intent)](bill, compute(bill), params or {})
    assert isinstance(data, AnswerData)
    return data, render(Intent(intent), data, bill)


def sentences(t):
    return re.split(r"(?<=[.!?])\s+(?=[A-Z])", t.strip())


def test_every_intent_registered():
    assert set(HANDLERS) >= set(TEMPLATE_INTENTS)


@pytest.mark.parametrize("path", golden_paths(), ids=lambda p: p.stem)
@pytest.mark.parametrize("intent", TEMPLATE_INTENTS, ids=lambda i: i.value)
def test_golden_answers_are_short_and_clean(path, intent):
    bill = bill_from_golden(path)
    data, text = ask(intent, bill)
    assert text and 1 <= len(sentences(text)) <= 4, text
    assert data.answer_kind in {"exact", "estimate", "not_available", "partial"}
    assert (data.answer_kind == "estimate") == text.startswith("Estimate:") or data.answer_kind != "estimate"
    if data.answer_kind == "estimate":
        assert text.startswith("Estimate:")


@pytest.mark.parametrize("intent", TEMPLATE_INTENTS, ids=lambda i: i.value)
def test_empty_bill_says_what_is_missing(intent):
    data, text = ask(intent, make_bill())
    assert data.answer_kind in {"not_available", "partial"}
    assert "doesn't show" in text or "does not show" in text or "no net-metering" in text, text
    assert 1 <= len(sentences(text)) <= 4


def test_q1_standard_connection():
    d, t = ask("net_metering_check", G("KESC_0008"))
    assert "standard connection" in t and not d.numbers["net_metered"]


def test_q1_negative_units_evidence():
    d, t = ask("net_metering_check", G("LESCO_0005"))
    assert d.numbers["net_metered"] and "negative" in t.lower()
    assert any("negative" in e for e in d.fields_used + d.steps) or d.steps


def test_q1_printed_evidence_listed():
    b = make_bill(net_metering_evidence=["Net Metering customer", "Export register 120 kWh"])
    d, t = ask("net_metering_check", b)
    assert "net-metered" in t and "Net Metering customer" in t and "Export register" in t


def test_q2_max_month():
    _, t = ask("history_extremes", G("KESC_0008"))
    assert "July 2025" in t and "239" in t


def test_q2_ties_listed():
    b = make_bill(bill_month="2026-03", units_consumed=1,
                  history=[("2026-01", 9, None, None), ("2026-02", 9, None, None), ("2026-03", 1, None, None)])
    _, t = ask("history_extremes", b)
    assert "January 2026" in t and "February 2026" in t


def test_q3_fpa_amount_month_unknown():
    _, t = ask("fpa_charge", G("KESC_0008"))
    assert "PKR 125.27" in t and "doesn't print" in t


def test_q3_fpa_month_and_multiple_lines():
    b = make_bill(fpa_month_raw="Feb-26", charges=[
        {"label_as_printed": "FCA : Feb-26", "type": "fpa", "amount": {"raw": "100.00", "value": 100.0}},
        {"label_as_printed": "FPA on GST", "type": "fpa", "amount": {"raw": "17.50", "value": 17.5}}])
    d, t = ask("fpa_charge", b)
    assert "February 2026" in t and "PKR 100.00" in t and "PKR 17.50" in t and "PKR 117.50" in t


def test_q3_no_fpa():
    _, t = ask("fpa_charge", G("IESCO_0004"))
    assert "doesn't show" in t


def test_q4_computed_difference():
    d, t = ask("late_payment", G("KESC_0008"))
    assert "PKR 286" in t and "computed" in t


def test_q4_printed_tiers():
    b = make_bill(payable_within_due_date=1000, payable_after_due_date=1100, late_payment_lines=[
        {"label": "LP surcharge", "amount": {"raw": "50.00", "value": 50.0}, "date_raw": "10 Jan 2026"},
        {"label": "LP surcharge 2", "amount": {"raw": "100.00", "value": 100.0}, "date_raw": "20 Jan 2026"}])
    _, t = ask("late_payment", b)
    assert "PKR 50.00" in t and "PKR 100.00" in t and "highest" in t.lower()


def test_q4_missing_after_due():
    _, t = ask("late_payment", G("LESCO_0005"))
    assert "doesn't show" in t


def test_q5_more_than_last_year():
    d, t = ask("compare_same_month_last_year", G("KESC_0008"))
    assert "more" in t and "141" in t and "151" in t and "April 2025" in t


def test_q5_not_in_history():
    b = make_bill(bill_month="2026-04", units_consumed=77,
                  history=[("2026-02", 5, None, None), ("2026-03", 6, None, None)])
    _, t = ask("compare_same_month_last_year", b)
    assert "doesn't show" in t and "April 2025" in t and "77" not in t


def test_q5_same_month_found_on_other_golden():
    _, t = ask("compare_same_month_last_year", G("IESCO_0004"))
    assert "September 2025" in t


def test_q6_both_readings():
    d, t = ask("history_average", G("KESC_0008"))
    assert "156.4" in t and "156.0" in t and "151" in t


def test_q6_same_readings_say_so():
    b = make_bill(bill_month="2026-03", units_consumed=10,
                  history=[("2026-01", 10, None, None), ("2026-02", 10, None, None), ("2026-03", 10, None, None)])
    _, t = ask("history_average", b)
    assert "same" in t


def test_q7_totals_and_average():
    d, t = ask("summer_vs_winter", G("KESC_0008"))
    assert "331" in t and "639" in t and "308" in t and "110.3" in t
    assert "June 2025" in t and "February 2026" in t


def test_q7_missing_season():
    _, t = ask("summer_vs_winter", G("IESCO_0004"))  # Sep-25..Aug-26: has Jun-Aug and Dec-Feb
    assert "summer" in t.lower()
    b = make_bill(bill_month="2026-04", units_consumed=1,
                  history=[("2026-03", 10, None, None), ("2026-04", 1, None, None)])
    _, t2 = ask("summer_vs_winter", b)
    assert "doesn't show" in t2


def test_q8_no_payment_column():
    _, t = ask("payment_history_check", G("KESC_0008"))
    assert "doesn't show" in t


def test_q8_missing_payment_flagged():
    d, t = ask("payment_history_check", G("IESCO_0004"))
    assert "July 2026" in t and "not every" in t.lower() or "No" in t


def test_q8_all_paid():
    b = make_bill(bill_month="2026-03", units_consumed=1, history=[
        ("2026-01", 10, 100, 100), ("2026-02", 10, 200, 250)])
    d, t = ask("payment_history_check", b)
    assert t.startswith("Yes")


def test_q8_partial_payment():
    b = make_bill(bill_month="2026-03", units_consumed=1, history=[
        ("2026-01", 10, 100, 40), ("2026-02", 10, 200, 200)])
    _, t = ask("payment_history_check", b)
    assert "January 2026" in t and "PKR 40" in t


def test_q9_up():
    _, t = ask("trend_last_3_months", G("KESC_0008"))
    assert t.startswith("Up") and "88" in t and "115" in t and "151" in t


def test_q9_mixed_and_too_short():
    b = make_bill(bill_month="2026-03", units_consumed=20,
                  history=[("2026-01", 10, None, None), ("2026-02", 30, None, None), ("2026-03", 20, None, None)])
    _, t = ask("trend_last_3_months", b)
    assert "up" in t.lower() and "down" in t.lower()
    _, t2 = ask("trend_last_3_months", make_bill(history=[("2026-01", 10, None, None)]))
    assert "doesn't show" in t2


def test_q10_forecast():
    d, t = ask("forecast_next_month", G("KESC_0008"))
    assert t.startswith("Estimate:") and "average" in t and "156" in t and "May 2025" in t and "138" in t
    assert d.answer_kind == "estimate"


def test_q11_fallback_current_bill():
    d, t = ask("annual_budget", G("KESC_0008"))
    assert t.startswith("Estimate:") and "PKR 3,430.24" in t


def test_q11_average_of_history():
    d, t = ask("annual_budget", G("IESCO_0004"))
    assert t.startswith("Estimate:") and "average" in t and "12" in t


def test_q12_both_readings():
    _, t = ask("estimate_same_units", G("IESCO_0004"))
    assert t.startswith("Estimate:") and "PKR 3,198" in t and "PKR 971" in t


def test_q12_cost_per_unit_only():
    _, t = ask("estimate_same_units", G("KESC_0008"))
    assert "PKR 2,612" in t and "115" in t


def test_pii_scrubbed_from_output():
    b = make_bill(net_metering_evidence=["Meter number: 99887766 export register"])
    _, t = ask("net_metering_check", b)
    assert "99887766" not in t


def test_negative_units_do_not_produce_nonsense_forecast_or_percent():
    _, t10 = ask("forecast_next_month", G("LESCO_0005"))
    assert "meaningful" in t10
    _, t6 = ask("history_average", G("LESCO_0005"))
    assert "-430" not in t6
    _, t12 = ask("estimate_same_units", G("LESCO_0005"))
    assert "credit" in t12


def test_q8_long_list_is_capped():
    _, t = ask("payment_history_check", G("LESCO_0006"))
    assert "more months" in t and len(sentences(t)) <= 4


def test_q8_singular_when_exactly_one_extra_month():
    months = ["2025-01", "2025-02", "2025-03", "2025-04", "2025-05"]
    b = make_bill(bill_month="2025-07", units_consumed=1,
                  history=[("2025-06", 100, 500, 500)] + [(m, 100, 500, None) for m in months])
    _, t = ask("payment_history_check", b)
    assert "1 more month " in t and "1 more months" not in t


def test_thousands_separator_in_units():
    _, t = ask("history_extremes", make_bill(bill_month="2026-01", units_consumed=1, history=[("2026-01", 1017, None, None)]))
    assert "1,017 units" in t
