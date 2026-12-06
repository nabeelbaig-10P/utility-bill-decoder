from types import SimpleNamespace as CR

from billdecoder.consensus import LEVEL1_FIELDS, merge
from billdecoder.schema import ExtendedBill, HistoryRow, LineItem, Printed


def P(v):
    return Printed(raw=None if v is None else str(v), value=v)


def bill(**kw):
    d = {"is_electricity_bill": True}
    for k, v in kw.items():
        if k == "provider":
            d[k] = v
        elif k in ("charges", "taxes"):
            d[k] = [LineItem(type=t, amount=P(a)) for t, a in v]
        elif k == "history":
            d[k] = [HistoryRow(month=m, units=P(u)) for m, u in v]
        else:
            d[k] = P(v)
    return ExtendedBill(**d)


def nochecks(b):
    return []


def sum_check(b):
    # current_bill must equal total_charges + total_taxes
    tc, tt, cb = b.total_charges.value, b.total_taxes.value, b.current_bill.value
    ok = None if None in (tc, tt, cb) else abs(tc + tt - cb) <= 1
    return [CR(name="sum", passed=ok, detail="", fields=["total_charges", "total_taxes", "current_bill"])]


def test_fields_list():
    assert len(LEVEL1_FIELDS) == 19 and "history" in LEVEL1_FIELDS


def test_agreed_and_missing():
    a = bill(tariff="A1", arrears=None)
    r = merge([a, a.model_copy(deep=True)], check_fn=nochecks)
    assert r.field_status["tariff"] == "agreed"
    assert r.field_status["arrears"] == "missing"
    assert r.bill.tariff.value == "A1" and r.disputed == []


def test_single_candidate():
    r = merge([bill(tariff="A1")], check_fn=nochecks)
    assert r.field_status["tariff"] == "agreed" and r.bill.tariff.value == "A1"


def test_math_resolved():
    a = bill(total_charges=90, total_taxes=10, current_bill=100)
    b = bill(total_charges=80, total_taxes=10, current_bill=100)
    r = merge([b, a], check_fn=sum_check)
    assert r.bill.total_charges.value == 90
    assert r.field_status["total_charges"] == "math_resolved"
    assert "total_charges" in r.disputed


def test_reread_resolved_majority():
    a, b = bill(units_consumed=100), bill(units_consumed=110)
    calls = []

    def rr(fields):
        calls.append(fields)
        return [bill(units_consumed=110), bill(units_consumed=110)]
    r = merge([a, b], check_fn=nochecks, reread_fn=rr)
    assert r.bill.units_consumed.value == 110
    assert r.field_status["units_consumed"] == "reread_resolved"
    assert calls == [["units_consumed"]]


def test_tie_uncertain_primary():
    a, b = bill(units_consumed=100), bill(units_consumed=110)
    r = merge([a, b], check_fn=nochecks, reread_fn=lambda f: [bill(units_consumed=100), bill(units_consumed=110)])
    # 2 vs 2 -> tie -> primary value
    assert r.field_status["units_consumed"] == "uncertain"
    assert r.bill.units_consumed.value == 100


def test_no_reread_fn_conflict_uncertain_primary():
    r = merge([bill(units_consumed=100), bill(units_consumed=110)], check_fn=nochecks)
    assert r.field_status["units_consumed"] == "uncertain"
    assert r.bill.units_consumed.value == 100


def test_null_vs_value_reread_confirms_value():
    r = merge([bill(arrears=None), bill(arrears=5)], check_fn=nochecks,
              reread_fn=lambda f: [bill(arrears=5), bill(arrears=5)])
    assert r.bill.arrears.value == 5 and r.field_status["arrears"] == "reread_resolved"


def test_null_vs_value_reread_confirms_null():
    r = merge([bill(arrears=5), bill(arrears=None)], check_fn=nochecks,
              reread_fn=lambda f: [bill(arrears=None), bill(arrears=None)])
    assert r.bill.arrears.value is None and r.field_status["arrears"] == "reread_resolved"


def test_null_vs_value_no_reread():
    r = merge([bill(arrears=5), bill(arrears=None)], check_fn=nochecks)
    assert r.bill.arrears.value == 5 and r.field_status["arrears"] == "uncertain"
    r = merge([bill(arrears=None), bill(arrears=5)], check_fn=nochecks)
    assert r.bill.arrears.value is None and r.field_status["arrears"] == "uncertain"


def test_three_candidates_majority_by_reread_pool():
    cands = [bill(tariff="A"), bill(tariff="B"), bill(tariff="B")]
    r = merge(cands, check_fn=nochecks, reread_fn=lambda f: [bill(tariff="A")])
    # B=2, A=2 -> tie
    assert r.field_status["tariff"] == "uncertain"
    r = merge(cands, check_fn=nochecks, reread_fn=lambda f: [bill(tariff="B")])
    assert r.bill.tariff.value == "B" and r.field_status["tariff"] == "reread_resolved"


def test_provider():
    r = merge([bill(provider="KE"), bill(provider="LESCO")], check_fn=nochecks,
              reread_fn=lambda f: [bill(provider="KE"), bill(provider="KE")])
    assert r.bill.provider == "KE" and r.field_status["provider"] == "reread_resolved"


def test_list_agreed():
    c = [("energy", 50), ("fixed", 40)]
    r = merge([bill(charges=c), bill(charges=c)], check_fn=nochecks)
    assert r.field_status["charges"] == "agreed"
    assert r.field_status["taxes"] == "missing"


def test_list_sum_resolved():
    a = bill(charges=[("energy", 50), ("fixed", 40)], total_charges=90)
    b = bill(charges=[("energy", 50), ("fixed", 4)], total_charges=90)
    r = merge([b, a], check_fn=nochecks)
    assert [c.amount.value for c in r.bill.charges] == [50, 40]
    assert r.field_status["charges"] == "math_resolved"


def test_list_reread_and_tie():
    a = bill(taxes=[("gst", 10)])
    b = bill(taxes=[("gst", 11)])
    calls = []

    def rr(f):
        calls.append(f)
        return [bill(taxes=[("gst", 11)]), bill(taxes=[("gst", 11)])]
    r = merge([a, b], check_fn=nochecks, reread_fn=rr)
    assert r.bill.taxes[0].amount.value == 11 and r.field_status["taxes"] == "reread_resolved"
    assert calls == [["taxes"]]
    r = merge([a, b], check_fn=nochecks)
    assert r.field_status["taxes"] == "uncertain" and r.bill.taxes[0].amount.value == 10


def test_history():
    a = bill(history=[("2026-01", 100)])
    b = bill(history=[("2026-01", 120)])
    r = merge([a, b], check_fn=nochecks, reread_fn=lambda f: [bill(history=[("2026-01", 120)])])
    assert r.bill.history[0].units.value == 120 and r.field_status["history"] == "reread_resolved"


def test_no_mutation_and_deterministic():
    cands = [bill(units_consumed=100, charges=[("energy", 5)]), bill(units_consumed=110, charges=[("energy", 6)])]
    snap = [c.model_copy(deep=True) for c in cands]
    r1 = merge(cands, check_fn=nochecks)
    r2 = merge(cands, check_fn=nochecks)
    assert cands == snap
    assert r1.model_dump() == r2.model_dump()
    assert r1.bill is not cands[0]
