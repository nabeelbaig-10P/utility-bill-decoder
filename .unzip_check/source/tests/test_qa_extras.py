import re

import pytest

from billdecoder.facts import compute
from billdecoder.qa.handlers import HANDLERS, Intent
from billdecoder.qa.templates import render
from tests.helpers_qa import bill_from_golden, golden_paths, make_bill

EXTRAS = [i for i in Intent][12:]
PARAMS = {Intent.history_count_threshold: {"threshold": 200}, Intent.estimate_cost_for_units: {"units": 300},
          Intent.estimate_savings: {"units_reduction": 20}, Intent.specific_line: {"label": "fpa"}}


def G(stem):
    return bill_from_golden(next(p for p in golden_paths() if p.stem == stem))


def ask(intent, bill, params=None):
    intent = Intent(intent)
    data = HANDLERS[intent](bill, compute(bill), params if params is not None else PARAMS.get(intent, {}))
    return data, render(intent, data, bill)


def sentences(t):
    return re.split(r"(?<=[.!?])\s+(?=[A-Z])", t.strip())


def test_all_intents_registered():
    assert set(HANDLERS) == set(Intent)
    assert len(EXTRAS) == 17


@pytest.mark.parametrize("path", golden_paths(), ids=lambda p: p.stem)
@pytest.mark.parametrize("intent", EXTRAS, ids=lambda i: i.value)
def test_extras_on_goldens_are_short(path, intent):
    _, t = ask(intent, bill_from_golden(path))
    assert 1 <= len(sentences(t)) <= 4, t


@pytest.mark.parametrize("intent", EXTRAS, ids=lambda i: i.value)
def test_extras_on_empty_bill(intent):
    d, t = ask(intent, make_bill())
    assert d.answer_kind in {"not_available", "partial"}
    assert 1 <= len(sentences(t)) <= 4
    assert "doesn't show" in t or intent is Intent.other, t


def test_guide_tax_answer_snapshot():
    b = G("KESC_0008")
    for tax in b.taxes:
        if tax.type == "municipal_tax":
            tax.label_as_printed = "MUCT (KMC)"
        elif tax.type == "gst":
            tax.label_as_printed = "Sales Tax"
        elif tax.type == "electricity_duty":
            tax.label_as_printed = "Electricity Duty"
    _, t = ask("tax_total_and_share", b)
    assert t == ("Taxes and duties total PKR 569.62 out of your current bill of PKR 3,430.24, or about 16.6%. "
                 "The bill shows a split of 83.39% energy charges and 16.61% taxes. "
                 "The tax lines are sales tax (PKR 520.21), electricity duty (PKR 29.41) and MUCT (KMC) (PKR 20.00).")


def test_guide_history_count_snapshot():
    _, t = ask("history_count_threshold", G("KESC_0008"), {"threshold": 200})
    assert t == ("Two of the 12 previous months exceeded 200 units: July 2025 (239) and August 2025 (203). "
                 "The current month used 151 units, so the count is two whether or not the current month is included.")


def test_history_count_current_changes_count():
    b = make_bill(bill_month="2026-03", units_consumed=300,
                  history=[("2026-01", 250, None, None), ("2026-02", 100, None, None), ("2026-03", 300, None, None)])
    _, t = ask("history_count_threshold", b, {"threshold": 200})
    assert t.startswith("One of the 2 previous months exceeded 200 units") and "two" in t.lower().split("count")[-1]


def test_history_count_none_and_below():
    _, t = ask("history_count_threshold", G("KESC_0008"), {"threshold": 5000})
    assert t.startswith("None of the 12")
    _, t2 = ask("history_count_threshold", G("KESC_0008"), {"threshold": 100, "direction": "below"})
    assert "below 100 units" in t2 and "January 2026 (96)" in t2


def test_amount_and_due_date():
    _, t = ask("amount_to_pay", G("KESC_0008"))
    assert "PKR 3,430" in t and "21 Apr 2026" in t and "PKR 3,716" in t
    _, t2 = ask("due_date", G("KESC_0008"))
    assert "21 Apr 2026" in t2


def test_units_used_and_meter_check():
    _, t = ask("units_used", G("KESC_0008"))
    assert "151 units" in t and "8,819" in t and "8,970" in t
    _, t2 = ask("meter_reading_check", G("KESC_0008"))
    assert "151" in t2 and "matches" in t2
    b = make_bill(previous_reading=100, current_reading=160, units_consumed=50)
    d, t3 = ask("meter_reading_check", b)
    assert "60" in t3 and "50" in t3 and "doesn't match" in t3


def test_charge_breakdown_and_specific_line():
    _, t = ask("charge_breakdown", G("KESC_0008"))
    assert "PKR 900.00" in t and "PKR 2,860.62" in t
    _, t2 = ask("specific_line", G("KESC_0008"), {"label": "fpa"})
    assert "PKR 125.27" in t2
    _, t3 = ask("specific_line", G("KESC_0008"), {"label": "zzz"})
    assert "doesn't show" in t3


def test_compare_previous_and_cost_per_unit():
    _, t = ask("compare_previous_month", G("KESC_0008"))
    assert "151" in t and "115" in t and "36 units more" in t
    _, t2 = ask("cost_per_unit", G("KESC_0008"))
    assert "PKR 22.72" in t2 and "computed" in t2.lower()


def test_estimates_are_labelled():
    for name in ("estimate_cost_for_units", "estimate_savings"):
        d, t = ask(name, G("KESC_0008"))
        assert d.answer_kind == "estimate" and t.startswith("Estimate:")
    _, t = ask("estimate_cost_for_units", G("KESC_0008"))
    assert "PKR 6,815" in t  # 300 x 22.7168
    _, t = ask("estimate_savings", G("KESC_0008"))
    assert "PKR 454" in t  # 20 x 22.7168
    d, t = ask("estimate_savings", G("KESC_0008"), {})
    assert "doesn't show" in t or "how many units" in t


def test_arrears_tariff_summary_why_high_other():
    _, t = ask("arrears_explained", G("KESC_0008"))
    assert "0.53" in t and "credit" in t
    _, t = ask("tariff_and_load_explained", G("KESC_0008"))
    assert "A1-R" in t and "3 kW" in t
    _, t = ask("bill_summary", G("KESC_0008"))
    assert "PKR 3,430.24" in t and "151 units" in t
    _, t = ask("why_bill_high", G("KESC_0008"))
    assert "151 units" in t
    d, t = ask("other", G("KESC_0008"))
    assert d.answer_kind == "not_available"
