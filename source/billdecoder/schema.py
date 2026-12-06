"""Pydantic models and provider-safe JSON schemas.

No model here has a field for personal identifiers; the schema has nowhere to put them.
"""
from __future__ import annotations

from typing import Any, Literal, get_args

from pydantic import BaseModel, ConfigDict

ChargeType = Literal["energy", "fixed", "fpa", "quarterly_adjustment", "surcharge",
                     "meter_rent", "subsidy", "other"]
TaxType = Literal["gst", "electricity_duty", "income_tax", "municipal_tax", "other_tax"]
LineType = Literal["energy", "fixed", "fpa", "quarterly_adjustment", "surcharge",
                   "meter_rent", "subsidy", "other",
                   "gst", "electricity_duty", "income_tax", "municipal_tax", "other_tax"]
Provider = Literal["KE", "LESCO", "IESCO"]
ImageQuality = Literal["good", "fair", "poor"]
FieldStatus = Literal["agreed", "math_resolved", "reread_resolved", "uncertain", "missing"]
FIELD_STATUSES: tuple[str, ...] = get_args(FieldStatus)

LEVEL1_KEYS: tuple[str, ...] = (
    "provider", "tariff", "sanctioned_load_kw", "bill_month", "reading_date", "issue_date",
    "due_date", "previous_reading", "current_reading", "units_consumed", "charges",
    "total_charges", "taxes", "total_taxes", "current_bill", "arrears",
    "payable_within_due_date", "payable_after_due_date",
)


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Printed(_Base):
    raw: str | None = None
    value: float | int | str | None = None


class LineItem(_Base):
    label_as_printed: str | None = None
    section_as_printed: str | None = None
    type: LineType
    amount: Printed = Printed()


class HistoryRow(_Base):
    month_raw: str | None = None
    month: str | None = None
    units: Printed | None = None
    bill_amount: Printed | None = None
    payment: Printed | None = None


class LabelledPercent(_Base):
    label: str | None = None
    percent: float | None = None


class LatePaymentLine(_Base):
    label: str | None = None
    amount: Printed = Printed()
    date_raw: str | None = None


class LabelledAmount(_Base):
    label: str | None = None
    amount: Printed = Printed()


class RateLine(_Base):
    label: str | None = None
    rate: Printed | None = None
    units: Printed | None = None


class ExtendedBill(_Base):
    is_electricity_bill: bool
    provider: Provider | None = None
    provider_evidence: str | None = None
    tariff: Printed = Printed()
    sanctioned_load_kw: Printed = Printed()
    bill_month: Printed = Printed()
    reading_date: Printed = Printed()
    issue_date: Printed = Printed()
    due_date: Printed = Printed()
    previous_reading: Printed = Printed()
    current_reading: Printed = Printed()
    units_consumed: Printed = Printed()
    charges: list[LineItem] = []
    total_charges: Printed = Printed()
    taxes: list[LineItem] = []
    total_taxes: Printed = Printed()
    current_bill: Printed = Printed()
    arrears: Printed = Printed()
    payable_within_due_date: Printed = Printed()
    payable_after_due_date: Printed = Printed()
    history: list[HistoryRow] = []  # oldest to newest, as printed
    printed_percentages: list[LabelledPercent] = []
    meter_multiplier: Printed | None = None
    rate_lines: list[RateLine] = []
    late_payment_lines: list[LatePaymentLine] = []
    other_printed_amounts: list[LabelledAmount] = []
    net_metering_evidence: list[str] = []
    total_fpa: Printed | None = None
    fpa_month_raw: str | None = None
    unreadable_fields: list[str] = []
    image_quality: ImageQuality = "good"
    notes_for_reader: str | None = None


class Level1Charge(_Base):
    type: ChargeType
    amount: float | None = None


class Level1Tax(_Base):
    type: TaxType
    amount: float | None = None


class Level1(_Base):
    provider: Provider | None
    tariff: str | None
    sanctioned_load_kw: float | None
    bill_month: str | None
    reading_date: str | None
    issue_date: str | None
    due_date: str | None
    previous_reading: float | None
    current_reading: float | None
    units_consumed: float | None
    charges: list[Level1Charge]
    total_charges: float | None
    taxes: list[Level1Tax]
    total_taxes: float | None
    current_bill: float | None
    arrears: float | None
    payable_within_due_date: float | None
    payable_after_due_date: float | None


class BillResult(_Base):
    extended: ExtendedBill
    level1: dict[str, Any]
    field_status: dict[str, str]
    validation: list[dict[str, Any]]
    warnings: list[str]
    models_used: list[str]
    timings: dict[str, Any]
    cache_hits: int
    image_sha: str


class Answer(_Base):
    text: str
    answer_kind: str
    steps: list[str]
    fields_used: list[str]
    intent: str
    source: str


# ---------------------------------------------------------------- JSON schemas

_STRIP = {"title", "default", "format", "minLength", "maxLength", "pattern", "minimum",
          "maximum", "exclusiveMinimum", "exclusiveMaximum", "minItems", "maxItems",
          "description", "examples"}


def _clean(node: Any, defs: dict[str, Any]) -> Any:
    if isinstance(node, list):
        return [_clean(n, defs) for n in node]
    if not isinstance(node, dict):
        return node
    if "$ref" in node:
        return _clean(defs[node["$ref"].rsplit("/", 1)[-1]], defs)
    out: dict[str, Any] = {}
    for k, v in node.items():
        if k in _STRIP or k == "$defs":
            continue
        if k == "properties":
            out[k] = {pk: _clean(pv, defs) for pk, pv in v.items()}
        else:
            out[k] = _clean(v, defs)
    if "anyOf" in out:  # integer is redundant next to number
        branches = out["anyOf"]
        if {"type": "number"} in branches:
            out["anyOf"] = [b for b in branches if b != {"type": "integer"}]
    if out.get("type") == "object" and "properties" in out:
        out["additionalProperties"] = False
        out["required"] = list(out["properties"])
    return out


def _provider_safe_schema(model: type[BaseModel]) -> dict[str, Any]:
    raw = model.model_json_schema(mode="validation")
    return _clean(raw, raw.get("$defs", {}))


def extraction_json_schema() -> dict[str, Any]:
    """ExtendedBill schema accepted by strict structured-output modes."""
    return _provider_safe_schema(ExtendedBill)


def level1_json_schema() -> dict[str, Any]:
    return _provider_safe_schema(Level1)
