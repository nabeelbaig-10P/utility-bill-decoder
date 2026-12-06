"""Fill every ``Printed.value`` (and history months) from ``raw`` using normalize.py.

Pure: returns a copy plus warnings. Nothing is rounded or recalculated.
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from . import normalize as nz
from .schema import ExtendedBill, Printed

Parser = Callable[[str | None], Any]

SCALAR_PARSERS: dict[str, Parser] = {
    "tariff": nz.clean_tariff,
    "sanctioned_load_kw": nz.parse_load_kw,
    "bill_month": nz.parse_month,
    "reading_date": nz.parse_date,
    "issue_date": nz.parse_date,
    "due_date": nz.parse_date,
    "previous_reading": nz.parse_number,
    "current_reading": nz.parse_number,
    "units_consumed": nz.parse_number,
    "total_charges": nz.parse_amount,
    "total_taxes": nz.parse_amount,
    "current_bill": nz.parse_amount,
    "arrears": nz.parse_amount,
    "payable_within_due_date": nz.parse_amount,
    "payable_after_due_date": nz.parse_amount,
}


def _fill(p: Printed | None, parser: Parser, name: str, warnings: list[str]) -> Printed | None:
    if p is None:
        return None
    value = parser(p.raw)
    if p.raw is not None and p.raw.strip() and value is None and parser is not nz.clean_tariff:
        warnings.append(f"{name}: could not parse printed text")
    elif p.value is not None and value is not None and p.value != value:
        warnings.append(f"{name}: model value {p.value!r} differs from normalized {value!r}")
    return Printed(raw=p.raw, value=value)


def _month_index(ym: str) -> int:
    return int(ym[:4]) * 12 + int(ym[5:7]) - 1


def _index_ym(idx: int) -> str:
    return f"{idx // 12:04d}-{idx % 12 + 1:02d}"


def _bare_month(raw: str | None) -> int | None:
    """Month number if the printed text is a month name without a year (e.g. 'Apr')."""
    if not raw or not raw.strip():
        return None
    word = raw.strip().strip(".")
    probe = nz.parse_month(f"{word} 2000")
    return int(probe[5:7]) if probe else None


def _infer_history_years(out: ExtendedBill) -> None:
    """History is printed oldest to newest as consecutive months. Rows with a bare month name get their year
    by counting from an anchor row: the last row with a full month, or the newest row when its month name
    equals the bill month. A name that disagrees with the consecutive sequence stays None."""
    rows = out.history
    if not rows or all(h.month for h in rows):
        return
    anchor = next((i for i in range(len(rows) - 1, -1, -1) if rows[i].month), None)
    if anchor is None:
        bm = nz.parse_month(out.bill_month.raw) if out.bill_month and out.bill_month.raw else None
        last = len(rows) - 1
        if bm and _bare_month(rows[last].month_raw) == int(bm[5:7]):
            rows[last].month = bm
            anchor = last
    if anchor is None:
        return
    base = _month_index(rows[anchor].month)
    for i, h in enumerate(rows):
        if h.month:
            continue
        expected = _index_ym(base + (i - anchor))
        if _bare_month(h.month_raw) == int(expected[5:7]):
            h.month = expected


def materialize(bill: ExtendedBill) -> tuple[ExtendedBill, list[str]]:
    warnings: list[str] = []
    out = bill.model_copy(deep=True)
    for name, parser in SCALAR_PARSERS.items():
        setattr(out, name, _fill(getattr(out, name), parser, name, warnings))
    for name in ("meter_multiplier", "total_fpa"):
        setattr(out, name, _fill(getattr(out, name), nz.parse_number if name == "meter_multiplier"
                                 else nz.parse_amount, name, warnings))
    for section in ("charges", "taxes"):
        for i, item in enumerate(getattr(out, section)):
            item.amount = _fill(item.amount, nz.parse_amount, f"{section}[{i}]", warnings)
    for h in out.history:
        h.month = nz.parse_month(h.month_raw)
    _infer_history_years(out)
    for i, h in enumerate(out.history):
        if h.month_raw and h.month_raw.strip() and h.month is None:
            warnings.append(f"history[{i}].month: could not parse printed text")
        h.units = _fill(h.units, nz.parse_number, f"history[{i}].units", warnings)
        h.bill_amount = _fill(h.bill_amount, nz.parse_amount, f"history[{i}].bill_amount", warnings)
        h.payment = _fill(h.payment, nz.parse_amount, f"history[{i}].payment", warnings)
    for i, r in enumerate(out.rate_lines):
        r.rate = _fill(r.rate, nz.parse_amount, f"rate_lines[{i}].rate", warnings)
        r.units = _fill(r.units, nz.parse_number, f"rate_lines[{i}].units", warnings)
    for i, x in enumerate(out.late_payment_lines):
        x.amount = _fill(x.amount, nz.parse_amount, f"late_payment_lines[{i}]", warnings)
    for i, y in enumerate(out.other_printed_amounts):
        y.amount = _fill(y.amount, nz.parse_amount, f"other_printed_amounts[{i}]", warnings)
    return out, warnings


def scalar_values(bill: ExtendedBill) -> dict[str, Any]:
    """Normalized values of the 15 Level 1 scalar fields, computed from raw."""
    return {name: parser(getattr(bill, name).raw) for name, parser in SCALAR_PARSERS.items()}
