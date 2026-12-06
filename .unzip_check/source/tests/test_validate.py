import copy

from helpers import bill_from_golden, golden_paths

from billdecoder.materialize import materialize
from billdecoder.schema import ExtendedBill, HistoryRow, LabelledPercent, LineItem, Printed
from billdecoder.validate import CheckResult, fields_failed, run_checks


def V(v):
    return Printed(raw=None if v is None else str(v), value=v)


def mk(**kw):
    return ExtendedBill(is_electricity_bill=True, **kw)


def get(bill, name):
    (r,) = [r for r in run_checks(bill) if r.name == name]
    return r


def item(t, a):
    return LineItem(type=t, amount=V(a))


NAMES = ["readings_match_units", "charges_sum", "taxes_sum", "bill_total", "payable_within",
         "late_amount_not_lower", "dates_ordered", "bill_month_consistent",
         "history_consecutive", "percentages_sum"]


def test_all_names_present_in_order_and_empty_bill_all_skipped():
    res = run_checks(mk())
    assert [r.name for r in res] == NAMES
    assert all(r.passed is None for r in res)
    assert isinstance(res[0], CheckResult) and fields_failed(res) == set()


def test_goldens_run_and_verified_one_has_no_failures():
    for p in golden_paths():  # other goldens are unverified drafts: only require no crash
        b, _ = materialize(bill_from_golden(p))
        failed = [r for r in run_checks(b) if r.passed is False]
        if p.name.startswith("KESC_0008"):
            assert failed == [], failed


def test_never_mutates():
    b = mk(previous_reading=V(1), current_reading=V(5), units_consumed=V(9))
    before = copy.deepcopy(b)
    run_checks(b)
    assert b == before


# readings
def test_readings_pass_fail_skip_multiplier():
    n = "readings_match_units"
    assert get(mk(previous_reading=V(10), current_reading=V(25), units_consumed=V(15)), n).passed is True
    r = get(mk(previous_reading=V(10), current_reading=V(25), units_consumed=V(16)), n)
    assert r.passed is False and set(r.fields) == {"previous_reading", "current_reading", "units_consumed"}
    assert get(mk(previous_reading=V(10), current_reading=V(25), units_consumed=V(30),
                  meter_multiplier=V(2)), n).passed is True
    assert get(mk(previous_reading=V(10), units_consumed=V(30)), n).passed is None


# sums
def test_charges_sum():
    n = "charges_sum"
    ok = mk(charges=[item("fixed", 100), item("energy", 50.5)], total_charges=V(150))
    assert get(ok, n).passed is True  # within +-1
    bad = mk(charges=[item("fixed", 100)], total_charges=V(150))
    r = get(bad, n)
    assert r.passed is False and "total_charges" in r.fields
    assert get(mk(charges=[item("fixed", 100)]), n).passed is None
    assert get(mk(charges=[LineItem(type="fixed", amount=V(None))], total_charges=V(5)), n).passed is None


def test_taxes_sum():
    n = "taxes_sum"
    assert get(mk(taxes=[item("gst", 10), item("gst", 5)], total_taxes=V(15)), n).passed is True
    assert get(mk(taxes=[item("gst", 10)], total_taxes=V(15)), n).passed is False
    assert get(mk(taxes=[item("gst", 10)]), n).passed is None


def test_bill_total():
    n = "bill_total"
    assert get(mk(total_charges=V(100), total_taxes=V(20), current_bill=V(120.5)), n).passed is True
    assert get(mk(total_charges=V(100), total_taxes=V(20), current_bill=V(130)), n).passed is False
    assert get(mk(total_charges=V(100), current_bill=V(130)), n).passed is None


def test_payable_within():
    n = "payable_within"
    assert get(mk(current_bill=V(3430.24), arrears=V(-0.53), payable_within_due_date=V(3430)), n).passed is True
    # without arrears also accepted
    assert get(mk(current_bill=V(1000), arrears=V(500), payable_within_due_date=V(1000)), n).passed is True
    assert get(mk(current_bill=V(1000), arrears=V(500), payable_within_due_date=V(1800)), n).passed is False
    assert get(mk(current_bill=V(1000)), n).passed is None
    assert get(mk(current_bill=V(1000), payable_within_due_date=V(1000)), n).passed is True  # arrears null


def test_late_amount_not_lower():
    n = "late_amount_not_lower"
    assert get(mk(payable_within_due_date=V(100), payable_after_due_date=V(110)), n).passed is True
    assert get(mk(payable_within_due_date=V(100), payable_after_due_date=V(100)), n).passed is True
    assert get(mk(payable_within_due_date=V(100), payable_after_due_date=V(90)), n).passed is False
    assert get(mk(payable_within_due_date=V(100)), n).passed is None


def d(v):
    return V(v)


def test_dates_ordered():
    n = "dates_ordered"
    assert get(mk(reading_date=d("2026-04-03"), issue_date=d("2026-04-07"), due_date=d("2026-04-21")), n).passed is True
    r = get(mk(reading_date=d("2026-04-08"), issue_date=d("2026-04-07"), due_date=d("2026-04-21")), n)
    assert r.passed is False and "reading_date" in r.fields
    assert get(mk(issue_date=d("2026-04-07"), due_date=d("2026-04-01")), n).passed is False
    assert get(mk(issue_date=d("2026-04-07")), n).passed is None


def test_bill_month_consistent():
    n = "bill_month_consistent"
    assert get(mk(bill_month=d("2026-04"), reading_date=d("2026-04-03"), issue_date=d("2026-04-07")), n).passed is True
    assert get(mk(bill_month=d("2026-03"), issue_date=d("2026-04-07")), n).passed is True
    assert get(mk(bill_month=d("2024-01"), issue_date=d("2026-04-07")), n).passed is False
    assert get(mk(bill_month=d("2026-04")), n).passed is None
    assert get(mk(issue_date=d("2026-04-07")), n).passed is None


def test_history_consecutive():
    n = "history_consecutive"
    rows = lambda *ms: [HistoryRow(month_raw=m, month=m) for m in ms]  # noqa: E731
    assert get(mk(history=rows("2025-11", "2025-12", "2026-01")), n).passed is True
    assert get(mk(history=rows("2025-11", "2026-01")), n).passed is False
    assert get(mk(history=rows("2025-11", None)), n).passed is None
    assert get(mk(history=rows("2025-11")), n).passed is None


def test_percentages_sum():
    n = "percentages_sum"
    pc = lambda *xs: [LabelledPercent(label="x", percent=x) for x in xs]  # noqa: E731
    assert get(mk(printed_percentages=pc(60.5, 39.5)), n).passed is True
    assert get(mk(printed_percentages=pc(60, 20)), n).passed is False
    assert get(mk(), n).passed is None
    assert get(mk(printed_percentages=pc(60, None)), n).passed is None


def test_fields_failed():
    rs = [CheckResult("a", False, "", ["x", "y"]), CheckResult("b", True, "", ["z"]),
          CheckResult("c", None, "", ["w"])]
    assert fields_failed(rs) == {"x", "y"}


def test_readings_tolerate_rounding_of_printed_units():
    from billdecoder.materialize import materialize
    b = materialize(bill_from_golden(golden_paths()[0]))[0]
    b.previous_reading.value, b.current_reading.value, b.units_consumed.value = 1156.14, 1213.9, 58
    assert [c for c in run_checks(b) if c.name == "readings_match_units"][0].passed is True
