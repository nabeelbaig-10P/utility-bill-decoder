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


# ------------------------------------------------------------ union-free wire model
# What the vision models are asked to return: plain strings ("" = blank/unreadable),
# numbers carried as printed text. Python normalizes later.

WireProvider = Literal["KE", "LESCO", "IESCO", "unknown"]


def _s(v: str) -> str | None:
    v = v.strip()
    return v or None


def _p(v: str) -> Printed:
    return Printed(raw=_s(v), value=None)


def _po(v: str) -> Printed | None:
    r = _s(v)
    return Printed(raw=r, value=None) if r else None


class WireLineItem(_Base):
    label_as_printed: str
    section_as_printed: str
    type: LineType
    amount_raw: str


class WireHistoryRow(_Base):
    month_raw: str
    units_raw: str
    bill_amount_raw: str
    payment_raw: str


class WirePercent(_Base):
    label: str
    percent_raw: str


class WireLateLine(_Base):
    label: str
    amount_raw: str
    date_raw: str


class WireRateLine(_Base):
    label: str
    rate_raw: str
    units_raw: str


class WireAmount(_Base):
    label: str
    amount_raw: str


def _item(w: WireLineItem) -> LineItem:
    return LineItem(label_as_printed=_s(w.label_as_printed),
                    section_as_printed=_s(w.section_as_printed),
                    type=w.type, amount=_p(w.amount_raw))


def _percent(text: str) -> float | None:
    try:
        return float(text.replace("%", "").replace(",", "").strip())
    except ValueError:
        return None


class ExtractionWire(_Base):
    is_electricity_bill: bool
    provider: WireProvider
    provider_evidence: str
    tariff: str
    sanctioned_load_kw: str
    bill_month: str
    reading_date: str
    issue_date: str
    due_date: str
    previous_reading: str
    current_reading: str
    units_consumed: str
    charges: list[WireLineItem]
    total_charges: str
    taxes: list[WireLineItem]
    total_taxes: str
    current_bill: str
    arrears: str
    payable_within_due_date: str
    payable_after_due_date: str
    history: list[WireHistoryRow]
    printed_percentages: list[WirePercent]
    meter_multiplier_raw: str
    rate_lines: list[WireRateLine]
    late_payment_lines: list[WireLateLine]
    other_printed_amounts: list[WireAmount]
    net_metering_evidence: list[str]
    total_fpa_raw: str
    fpa_month_raw: str
    unreadable_fields: list[str]
    image_quality: ImageQuality
    notes_for_reader: str

    def to_extended(self) -> ExtendedBill:
        """Blank strings become None; values stay None until normalize.py fills them."""
        scalars = {k: _p(getattr(self, k)) for k in (
            "tariff", "sanctioned_load_kw", "bill_month", "reading_date", "issue_date",
            "due_date", "previous_reading", "current_reading", "units_consumed",
            "total_charges", "total_taxes", "current_bill", "arrears",
            "payable_within_due_date", "payable_after_due_date")}
        return ExtendedBill(
            is_electricity_bill=self.is_electricity_bill,
            provider=None if self.provider == "unknown" else self.provider,
            provider_evidence=_s(self.provider_evidence),
            **scalars,
            charges=[_item(c) for c in self.charges],
            taxes=[_item(t) for t in self.taxes],
            history=[HistoryRow(month_raw=_s(h.month_raw), units=_po(h.units_raw),
                                bill_amount=_po(h.bill_amount_raw), payment=_po(h.payment_raw))
                     for h in self.history],
            printed_percentages=[LabelledPercent(label=_s(x.label), percent=_percent(x.percent_raw))
                                 for x in self.printed_percentages],
            meter_multiplier=_po(self.meter_multiplier_raw),
            rate_lines=[RateLine(label=_s(r.label), rate=_po(r.rate_raw), units=_po(r.units_raw))
                        for r in self.rate_lines],
            late_payment_lines=[LatePaymentLine(label=_s(x.label), amount=_p(x.amount_raw),
                                                date_raw=_s(x.date_raw))
                                for x in self.late_payment_lines],
            other_printed_amounts=[LabelledAmount(label=_s(x.label), amount=_p(x.amount_raw))
                                   for x in self.other_printed_amounts],
            net_metering_evidence=[e for e in self.net_metering_evidence if e.strip()],
            total_fpa=_po(self.total_fpa_raw),
            fpa_month_raw=_s(self.fpa_month_raw),
            unreadable_fields=list(self.unreadable_fields),
            image_quality=self.image_quality,
            notes_for_reader=_s(self.notes_for_reader),
        )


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
    """Union-free schema of ExtractionWire for strict structured-output modes."""
    return _provider_safe_schema(ExtractionWire)


def level1_json_schema() -> dict[str, Any]:
    return _provider_safe_schema(Level1)
