from __future__ import annotations

import json

import pytest
from pydantic import BaseModel, ValidationError

from billdecoder import schema
from billdecoder.schema import (
    LEVEL1_KEYS,
    Answer,
    BillResult,
    ExtendedBill,
    ExtractionWire,
    HistoryRow,
    Level1,
    LineItem,
    Printed,
    extraction_json_schema,
    level1_json_schema,
)

GUIDE_KEYS = [
    "provider", "tariff", "sanctioned_load_kw", "bill_month", "reading_date", "issue_date",
    "due_date", "previous_reading", "current_reading", "units_consumed", "charges",
    "total_charges", "taxes", "total_taxes", "current_bill", "arrears",
    "payable_within_due_date", "payable_after_due_date",
]
PII_WORDS = ["name", "address", "cnic", "account", "consumer", "meter_no", "meter_number", "reference"]
SCALARS = [
    "tariff", "sanctioned_load_kw", "bill_month", "reading_date", "issue_date", "due_date",
    "previous_reading", "current_reading", "units_consumed", "total_charges", "total_taxes",
    "current_bill", "arrears", "payable_within_due_date", "payable_after_due_date",
]
BANNED = {"default", "format", "minLength", "maxLength", "pattern", "minimum", "maximum",
          "oneOf", "$ref", "$defs", "discriminator", "title", "const"}


def _blank_bill() -> dict:
    d: dict = {
        "is_electricity_bill": True, "provider": None, "provider_evidence": None,
        "charges": [], "taxes": [], "history": [], "printed_percentages": [],
        "meter_multiplier": None, "rate_lines": [], "late_payment_lines": [],
        "other_printed_amounts": [], "net_metering_evidence": [], "total_fpa": None,
        "fpa_month_raw": None, "unreadable_fields": [], "image_quality": "good",
        "notes_for_reader": None,
    }
    for k in SCALARS:
        d[k] = {"raw": None, "value": None}
    return d


def test_level1_keys_match_guide_order():
    assert list(LEVEL1_KEYS) == GUIDE_KEYS
    assert len(LEVEL1_KEYS) == 18
    assert list(Level1.model_fields) == GUIDE_KEYS


def test_printed_roundtrip():
    p = Printed(raw="38,209CR", value=-38209)
    assert p.model_dump() == {"raw": "38,209CR", "value": -38209}
    assert Printed().value is None
    assert Printed(raw="A1", value="A1").value == "A1"


def test_line_item_types_validated():
    LineItem(label_as_printed="x", section_as_printed="y", type="fpa", amount=Printed())
    LineItem(label_as_printed="x", section_as_printed="y", type="gst", amount=Printed())
    with pytest.raises(ValidationError):
        LineItem(label_as_printed="x", section_as_printed="y", type="bogus", amount=Printed())


def test_history_row_all_optional():
    row = HistoryRow()
    assert row.month is None and row.units is None


def test_extended_bill_accepts_blank_and_rejects_bad_provider():
    bill = ExtendedBill.model_validate(_blank_bill())
    assert bill.image_quality == "good"
    d = _blank_bill()
    d["provider"] = "XYZ"
    with pytest.raises(ValidationError):
        ExtendedBill.model_validate(d)
    d = _blank_bill()
    d["provider"] = "LESCO"
    assert ExtendedBill.model_validate(d).provider == "LESCO"


def test_level1_charge_and_tax_shape():
    l1 = Level1(
        provider="KE", tariff=None, sanctioned_load_kw=None, bill_month=None, reading_date=None,
        issue_date=None, due_date=None, previous_reading=None, current_reading=None,
        units_consumed=None, charges=[{"type": "energy", "amount": 10.5}], total_charges=None,
        taxes=[{"type": "gst", "amount": None}], total_taxes=None, current_bill=None,
        arrears=None, payable_within_due_date=None, payable_after_due_date=None,
    )
    out = l1.model_dump()
    assert list(out) == GUIDE_KEYS
    assert out["charges"] == [{"type": "energy", "amount": 10.5}]
    with pytest.raises(ValidationError):
        Level1.model_validate({**out, "charges": [{"type": "gst", "amount": 1}]})


def test_status_and_result_models():
    r = BillResult(extended=ExtendedBill.model_validate(_blank_bill()), level1={},
                   field_status={"tariff": "agreed"}, validation=[], warnings=[],
                   models_used=["a"], timings={}, cache_hits=0, image_sha="abc")
    assert r.cache_hits == 0
    a = Answer(text="t", answer_kind="number", steps=[], fields_used=[], intent="x", source="template")
    assert a.source == "template"
    assert set(schema.FIELD_STATUSES) == {
        "agreed", "math_resolved", "reread_resolved", "uncertain", "missing"}


def _all_models() -> list[type[BaseModel]]:
    return [v for v in vars(schema).values()
            if isinstance(v, type) and issubclass(v, BaseModel) and v is not BaseModel
            and v.__module__ == schema.__name__]


def test_no_pii_field_names():
    models = _all_models()
    assert models
    for m in models:
        for fname in m.model_fields:
            for w in PII_WORDS:
                assert w not in fname.lower(), f"{m.__name__}.{fname}"


def _walk(node, path="$"):
    if isinstance(node, dict):
        for k, v in node.items():
            assert k not in BANNED or path.endswith("properties"), f"{path}.{k} banned keyword"
            yield from _walk(v, f"{path}.{k}")
        yield path, node
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _walk(v, f"{path}[{i}]")


def _walk_nodes(node):
    if isinstance(node, dict):
        yield node
        for v in node.values():
            yield from _walk_nodes(v)
    elif isinstance(node, list):
        for v in node:
            yield from _walk_nodes(v)


@pytest.mark.parametrize("fn", [extraction_json_schema, level1_json_schema])
def test_json_schema_is_provider_safe(fn):
    s = fn()
    assert "$ref" not in json.dumps(s) and "$defs" not in s
    assert s["type"] == "object"
    n_objects = 0
    for node in _walk_nodes(s):
        if node.get("type") == "object" and "properties" in node:
            n_objects += 1
            assert node.get("additionalProperties") is False
            assert sorted(node["required"]) == sorted(node["properties"])
        for k in BANNED - {"title", "const"}:
            assert k not in node
    assert n_objects >= 2


def test_extraction_schema_is_union_free():
    s = extraction_json_schema()
    for node in _walk_nodes(s):
        for k in ("anyOf", "oneOf", "allOf", "not"):
            assert k not in node
        assert not isinstance(node.get("type"), list)
    props = s["properties"]
    assert "provider" in props and "net_metering_evidence" in props
    assert "unknown" in props["provider"]["enum"]
    assert props["tariff"] == {"type": "string"}
    assert props["is_electricity_bill"] == {"type": "boolean"}
    assert "value" not in json.dumps(s).replace("values", "")


def _wire_blank() -> dict:
    d = {k: "" for k in SCALARS}
    d.update(is_electricity_bill=True, provider="unknown", provider_evidence="",
             charges=[], taxes=[], history=[], printed_percentages=[], meter_multiplier_raw="",
             rate_lines=[], late_payment_lines=[], other_printed_amounts=[],
             net_metering_evidence=[], total_fpa_raw="", fpa_month_raw="",
             unreadable_fields=[], image_quality="good", notes_for_reader="")
    for k in SCALARS:
        d[k] = ""
    return d


def test_wire_to_extended_blank_is_none():
    b = ExtractionWire.model_validate(_wire_blank()).to_extended()
    assert isinstance(b, ExtendedBill)
    assert b.provider is None and b.provider_evidence is None
    assert b.tariff == Printed(raw=None, value=None)
    assert b.total_fpa is None and b.meter_multiplier is None and b.fpa_month_raw is None


def test_wire_to_extended_roundtrip():
    d = _wire_blank()
    d.update(provider="KE", tariff="A-1", arrears="38,209CR", total_fpa_raw="12.5",
             fpa_month_raw="MAR 2026", net_metering_evidence=["Solar export"],
             charges=[{"label_as_printed": "Cost", "section_as_printed": "Charges",
                       "type": "energy", "amount_raw": "1,000"}],
             history=[{"month_raw": "JAN 26", "units_raw": "100", "bill_amount_raw": "",
                       "payment_raw": "5"}],
             printed_percentages=[{"label": "Energy", "percent_raw": "83.39%"}],
             late_payment_lines=[{"label": "LPS", "amount_raw": "99", "date_raw": ""}])
    b = ExtractionWire.model_validate(d).to_extended()
    assert b.provider == "KE"
    assert b.arrears.raw == "38,209CR" and b.arrears.value is None
    assert b.total_fpa == Printed(raw="12.5")
    assert b.charges[0].amount.raw == "1,000" and b.charges[0].type == "energy"
    assert b.history[0].units.raw == "100" and b.history[0].bill_amount is None
    assert b.history[0].month_raw == "JAN 26"
    assert b.printed_percentages[0].percent == 83.39
    assert b.late_payment_lines[0].date_raw is None
    assert b.net_metering_evidence == ["Solar export"]


def test_level1_schema_key_order():
    assert list(level1_json_schema()["properties"]) == GUIDE_KEYS
