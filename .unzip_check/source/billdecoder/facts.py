"""Derived facts from a normalized ExtendedBill. Pure functions; no LLM, no rounding of printed values.

Every derived value is a `Derived` with the calculation steps, or None plus the reason it can't be computed.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .schema import ExtendedBill, LineItem, Printed

Number = int | float

TAX_TYPES = {"gst", "electricity_duty", "income_tax", "municipal_tax", "other_tax"}


@dataclass
class Derived:
    value: Number | None = None
    steps: list[str] = field(default_factory=list)
    reason: str | None = None


@dataclass
class Row:
    month: str | None
    units: Number | None
    bill: Number | None
    payment: Number | None
    is_current: bool = False


@dataclass
class Facts:
    current_units: Number | None
    current_month: str | None
    current_bill: Number | None
    rows: list[Row]
    prior_rows: list[Row]
    current_in_history: bool
    negative_unit_months: list[str]
    tax_total: Derived
    tax_share_pct: Derived
    cost_per_unit: Derived
    avg_units_prior: Derived
    avg_units_with_current: Derived
    avg_bill_history: Derived


def num(p: Printed | None) -> Number | None:
    if p is None or isinstance(p.value, str) or p.value is None:
        return None
    return p.value


def text(p: Printed | None) -> str | None:
    return p.value if p is not None and isinstance(p.value, str) else None


def add_months(month: str, delta: int) -> str:
    y, m = int(month[:4]), int(month[5:7])
    idx = y * 12 + (m - 1) + delta
    return f"{idx // 12:04d}-{idx % 12 + 1:02d}"


def _avg(vals: list[Number], what: str) -> Derived:
    if not vals:
        return Derived(None, [], f"no {what} printed")
    total = sum(vals)
    avg = total / len(vals)
    return Derived(avg, [f"{what}: sum {total:g} over {len(vals)} values = {avg:.2f}"])


def build_rows(bill: ExtendedBill) -> tuple[list[Row], bool]:
    rows = [Row(h.month, num(h.units), num(h.bill_amount), num(h.payment)) for h in bill.history]
    cur_units, cur_month = num(bill.units_consumed), text(bill.bill_month)
    current = False
    if rows:
        last = rows[-1]
        if cur_month is not None:
            current = last.month == cur_month
        elif cur_units is not None:
            current = last.units == cur_units
        if current:
            last.is_current = True
    return rows, current


def tax_lines(bill: ExtendedBill) -> list[LineItem]:
    return [t for t in bill.taxes if num(t.amount) is not None]


def compute(bill: ExtendedBill) -> Facts:
    rows, current = build_rows(bill)
    prior = [r for r in rows if not r.is_current]
    cur_units, cur_bill = num(bill.units_consumed), num(bill.current_bill)

    lines = tax_lines(bill)
    if lines:
        total = sum(num(t.amount) for t in lines)  # type: ignore[misc]
        tax_total = Derived(total, [f"sum of {len(lines)} printed tax lines = {total:.2f}"])
    elif num(bill.total_taxes) is not None:
        tax_total = Derived(num(bill.total_taxes), ["printed total taxes"])
    else:
        tax_total = Derived(None, [], "the bill shows no tax lines or total")
    if tax_total.value is not None and cur_bill:
        share = Derived(tax_total.value / cur_bill * 100,
                        [f"{tax_total.value:.2f} / {cur_bill:g} x 100 = {tax_total.value / cur_bill * 100:.2f}%"])
    else:
        share = Derived(None, [], "needs both the taxes and a non-zero current bill")

    if cur_bill is not None and cur_units:
        cpu = Derived(cur_bill / cur_units, [f"{cur_bill:g} / {cur_units:g} units = {cur_bill / cur_units:.4f}"])
    else:
        cpu = Derived(None, [], "needs the current bill and a non-zero units figure")

    prior_units = [r.units for r in prior if r.units is not None]
    with_cur = prior_units + ([cur_units] if cur_units is not None else [])
    bills = [r.bill for r in rows if r.bill is not None]
    return Facts(
        current_units=cur_units, current_month=text(bill.bill_month), current_bill=cur_bill,
        rows=rows, prior_rows=prior, current_in_history=current,
        negative_unit_months=[r.month or "?" for r in rows if r.units is not None and r.units < 0],
        tax_total=tax_total, tax_share_pct=share, cost_per_unit=cpu,
        avg_units_prior=_avg(prior_units, "history units"),
        avg_units_with_current=_avg(with_cur, "history units plus this month"),
        avg_bill_history=_avg(bills, "history bill amounts"),
    )
