import csv
import io
import json

from helpers import bill_from_golden, golden_paths

from billdecoder.level1 import project, to_csv_cell
from billdecoder.materialize import materialize
from billdecoder.schema import LEVEL1_KEYS, ExtendedBill, LineItem, Printed


def mat(**kw):
    kw = {k: (Printed(raw=v) if isinstance(v, str) else v) for k, v in kw.items()}
    return materialize(ExtendedBill(is_electricity_bill=True, **kw))[0]


def test_key_order_and_types_on_goldens():
    for p in golden_paths():
        d = project(materialize(bill_from_golden(p))[0])
        assert tuple(d) == LEVEL1_KEYS and len(d) == 18
        for c in d["charges"] + d["taxes"]:
            assert set(c) == {"type", "amount"} and isinstance(c["amount"], (int, float))
        assert isinstance(d["units_consumed"], (int, float))
        assert d["provider"] in ("KE", "LESCO", "IESCO")


def test_golden_matches_golden_level1_where_present():
    import json as j
    p = next(x for x in golden_paths() if x.name.startswith("KESC_0008"))
    g = j.loads(p.read_text())["level1"]
    d = project(materialize(bill_from_golden(p))[0])
    assert d == g


def test_null_case_and_empty_lists():
    d = project(mat())
    assert tuple(d) == LEVEL1_KEYS
    assert d["provider"] is None and d["tariff"] is None and d["arrears"] is None
    assert d["charges"] == [] and d["taxes"] == []


def test_cr_negative_and_amount_dropping():
    d = project(mat(arrears="38,209CR",
                    charges=[LineItem(type="fixed", amount=Printed(raw="900")),
                             LineItem(type="energy", amount=Printed(raw="0")),
                             LineItem(type="fpa", amount=Printed(raw=None)),
                             LineItem(type="subsidy", amount=Printed(raw="12.50CR"))]))
    assert d["arrears"] == -38209
    assert d["charges"] == [{"type": "fixed", "amount": 900}, {"type": "subsidy", "amount": -12.5}]


def test_provider_from_bill():
    b = ExtendedBill(is_electricity_bill=True, provider="LESCO")
    assert project(b)["provider"] == "LESCO"


def test_csv_cell_roundtrip():
    d = project(mat(tariff="A-1 \"x\"", arrears="5"))
    cell = to_csv_cell(d)
    assert "\n" not in cell and ": " not in cell and ", " not in cell
    buf = io.StringIO()
    csv.writer(buf).writerow(["B1", cell])
    assert '""tariff""' in buf.getvalue()
    row = next(csv.reader(io.StringIO(buf.getvalue())))
    assert json.loads(row[1]) == d


def test_subsidy_lines_are_always_negative():
    from billdecoder.level1 import project
    from billdecoder.schema import ExtendedBill, LineItem, Printed
    from helpers import bill_from_golden, golden_paths
    from billdecoder.materialize import materialize
    b = materialize(bill_from_golden(golden_paths()[0]))[0]
    b.charges = [LineItem(label_as_printed="Subsidies", section_as_printed="x", type="subsidy",
                          amount=Printed(raw="3332", value=3332)),
                 LineItem(label_as_printed="Relief", section_as_printed="x", type="subsidy",
                          amount=Printed(raw="-120.5", value=-120.5)),
                 LineItem(label_as_printed="Fixed", section_as_printed="x", type="fixed",
                          amount=Printed(raw="50", value=50))]
    amounts = [(c["type"], c["amount"]) for c in project(b)["charges"]]
    assert amounts == [("subsidy", -3332), ("subsidy", -120.5), ("fixed", 50)]
