from billdecoder.facts import compute
from tests.helpers_qa import bill_from_golden, golden_paths, make_bill, pr

KESC = next(p for p in golden_paths() if p.stem == "KESC_0008")
IESCO = next(p for p in golden_paths() if p.stem == "IESCO_0004")


def test_current_row_detected_when_history_has_13_rows():
    f = compute(bill_from_golden(KESC))
    assert f.current_in_history is True
    assert len(f.rows) == 13 and len(f.prior_rows) == 12
    assert f.rows[-1].is_current and not any(r.is_current for r in f.prior_rows)


def test_current_row_absent_when_history_stops_before_bill_month():
    f = compute(bill_from_golden(IESCO))
    assert f.current_in_history is False
    assert len(f.rows) == 12 and len(f.prior_rows) == 12


def test_units_equal_fallback_when_bill_month_missing():
    b = make_bill(units_consumed=50, history=[("2026-01", 40, None, None), ("2026-02", 50, None, None)])
    f = compute(b)
    assert f.current_in_history and len(f.prior_rows) == 1


def test_tax_share_has_steps():
    f = compute(bill_from_golden(KESC))
    assert round(f.tax_total.value, 2) == 569.62
    assert round(f.tax_share_pct.value, 1) == 16.6
    assert f.tax_total.steps


def test_nulls_give_reason_not_values():
    f = compute(make_bill())
    assert f.cost_per_unit.value is None and f.cost_per_unit.reason
    assert f.tax_total.value is None and f.tax_total.reason
    assert f.rows == [] and f.avg_units_prior.value is None


def test_negative_units_kept():
    b = make_bill(bill_month="2026-07", units_consumed=10,
                  history=[("2026-05", -5, None, None), ("2026-06", 15, None, None)])
    f = compute(b)
    assert f.avg_units_prior.value == 5
    assert f.negative_unit_months == ["2026-05"]


def test_cost_per_unit():
    f = compute(make_bill(current_bill=1000, units_consumed=100))
    assert f.cost_per_unit.value == 10
    assert compute(make_bill(current_bill=1000, units_consumed=0)).cost_per_unit.value is None


def test_month_helpers():
    from billdecoder.facts import add_months
    assert add_months("2026-01", -12) == "2025-01"
    assert add_months("2026-12", 1) == "2027-01"
