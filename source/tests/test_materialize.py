from helpers import bill_from_golden, golden_paths

from billdecoder.materialize import materialize, scalar_values
from billdecoder.schema import ExtendedBill, HistoryRow, LineItem, Printed


def P(raw):
    return Printed(raw=raw, value=None)


def test_fills_values_and_returns_copy():
    b = ExtendedBill(is_electricity_bill=True, tariff=P(" A1-R "), sanctioned_load_kw=P("3 kW"),
                     bill_month=P("Apr 2026"), reading_date=P("03 Apr 26"),
                     arrears=P("38,209CR"), current_bill=P("Rs. 3,430.24"),
                     charges=[LineItem(type="fixed", amount=P("900"))],
                     history=[HistoryRow(month_raw="APR25", units=P("141"))],
                     meter_multiplier=P("1"))
    out, warnings = materialize(b)
    assert out is not b and b.arrears.value is None
    assert out.tariff.value == "A1-R" and out.sanctioned_load_kw.value == 3
    assert out.bill_month.value == "2026-04" and out.reading_date.value == "2026-04-03"
    assert out.arrears.value == -38209 and out.current_bill.value == 3430.24
    assert out.charges[0].amount.value == 900
    assert out.history[0].month == "2025-04" and out.history[0].units.value == 141
    assert out.meter_multiplier.value == 1
    assert isinstance(warnings, list)


def test_blank_raw_gives_none():
    out, _ = materialize(ExtendedBill(is_electricity_bill=True, arrears=P("  "), tariff=P(None)))
    assert out.arrears.value is None and out.tariff.value is None


def test_warns_on_model_value_disagreement_and_unparseable():
    b = ExtendedBill(is_electricity_bill=True, current_bill=Printed(raw="100", value=999),
                     due_date=P("garbage"))
    out, warnings = materialize(b)
    assert out.current_bill.value == 100
    assert any("current_bill" in w for w in warnings)
    assert any("due_date" in w for w in warnings)
    assert out.due_date.value is None


def test_scalar_values():
    out, _ = materialize(ExtendedBill(is_electricity_bill=True, tariff=P("A1"), arrears=P("5CR")))
    s = scalar_values(out)
    assert len(s) == 15 and s["arrears"] == -5 and s["tariff"] == "A1" and s["due_date"] is None


def test_goldens_roundtrip():
    for p in golden_paths():
        out, warnings = materialize(bill_from_golden(p))
        assert warnings == []
        assert out.units_consumed.value is not None
