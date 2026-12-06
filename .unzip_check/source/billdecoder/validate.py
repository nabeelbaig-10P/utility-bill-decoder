"""Soft arithmetic and date checks. Report only: never mutates the bill."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date

from .schema import ExtendedBill, Printed

TOLERANCE = 1.0


@dataclass(frozen=True)
class CheckResult:
    name: str
    passed: bool | None  # None = skipped because an input is null
    detail: str
    fields: list[str] = field(default_factory=list)


def _v(bill: ExtendedBill, name: str):
    p: Printed | None = getattr(bill, name)
    return None if p is None else p.value


def _skip(name: str, detail: str, fields: list[str]) -> CheckResult:
    return CheckResult(name, None, f"skipped: {detail}", fields)


def _close(a: float, b: float) -> bool:
    return abs(a - b) <= TOLERANCE + 1e-9


def _rounds_to(a: float, b: float) -> bool:
    return abs(a - b) <= 0.5 + 1e-9


def check_readings(b: ExtendedBill) -> CheckResult:
    f = ["previous_reading", "current_reading", "units_consumed"]
    prev, cur, units = (_v(b, x) for x in f)
    if None in (prev, cur, units):
        return _skip("readings_match_units", "a reading or the units is null", f)
    diff = cur - prev
    mult = _v(b, "meter_multiplier") if b.meter_multiplier else None
    if _rounds_to(diff, units):  # printed units are usually rounded to whole units
        return CheckResult("readings_match_units", True, f"{cur} - {prev} = {units}", f)
    if mult not in (None, 0) and _rounds_to(diff * mult, units):
        return CheckResult("readings_match_units", True, f"({cur} - {prev}) x {mult} = {units}", f)
    return CheckResult("readings_match_units", False,
                       f"{cur} - {prev} = {diff} but units printed {units}", f)


def _sum_check(b: ExtendedBill, name: str, section: str, total: str) -> CheckResult:
    f = [total]
    items = getattr(b, section)
    t = _v(b, total)
    amounts = [i.amount.value for i in items]
    if t is None or not items or None in amounts:
        return _skip(name, f"{section} lines or {total} missing", f)
    s = sum(amounts)
    ok = _close(s, t)
    return CheckResult(name, ok, f"sum of {section} = {s:g}, printed {total} = {t:g}", f)


def check_charges(b: ExtendedBill) -> CheckResult:
    return _sum_check(b, "charges_sum", "charges", "total_charges")


def check_taxes(b: ExtendedBill) -> CheckResult:
    return _sum_check(b, "taxes_sum", "taxes", "total_taxes")


def check_bill_total(b: ExtendedBill) -> CheckResult:
    f = ["total_charges", "total_taxes", "current_bill"]
    c, t, cb = (_v(b, x) for x in f)
    if None in (c, t, cb):
        return _skip("bill_total", "a total is null", f)
    return CheckResult("bill_total", _close(c + t, cb), f"{c:g} + {t:g} vs current_bill {cb:g}", f)


def check_payable_within(b: ExtendedBill) -> CheckResult:
    f = ["current_bill", "arrears", "payable_within_due_date"]
    cb, ar, pw = (_v(b, x) for x in f)
    if cb is None or pw is None:
        return _skip("payable_within", "current_bill or payable_within_due_date is null", f)
    if _close(cb, pw):
        return CheckResult("payable_within", True, f"current_bill {cb:g} = payable {pw:g}", f)
    if ar is not None and _close(cb + ar, pw):
        return CheckResult("payable_within", True, f"{cb:g} + arrears {ar:g} = payable {pw:g}", f)
    return CheckResult("payable_within", False,
                       f"current_bill {cb:g} (arrears {ar}) does not give payable {pw:g}", f)


def check_late_amount(b: ExtendedBill) -> CheckResult:
    f = ["payable_within_due_date", "payable_after_due_date"]
    w, a = (_v(b, x) for x in f)
    if w is None or a is None:
        return _skip("late_amount_not_lower", "a payable amount is null", f)
    return CheckResult("late_amount_not_lower", a >= w, f"after {a:g} vs within {w:g}", f)


def _date(s: str | None) -> date | None:
    try:
        return date.fromisoformat(s) if s else None
    except ValueError:
        return None


def check_dates(b: ExtendedBill) -> CheckResult:
    order = ["reading_date", "issue_date", "due_date"]
    have = [(n, _date(_v(b, n))) for n in order]
    have = [(n, d) for n, d in have if d]
    if len(have) < 2:
        return _skip("dates_ordered", "fewer than two dates", order)
    bad = [(a, c) for (a, da), (c, dc) in zip(have, have[1:], strict=False) if da > dc]
    if bad:
        return CheckResult("dates_ordered", False, "out of order: " + ", ".join(f"{a} > {c}" for a, c in bad),
                           sorted({x for p in bad for x in p}))
    return CheckResult("dates_ordered", True, "reading <= issue <= due", [n for n, _ in have])


def _idx(s: str | None) -> int | None:
    try:
        y, m = s.split("-")[:2]
        return int(y) * 12 + int(m) - 1
    except (AttributeError, ValueError):
        return None


def check_bill_month(b: ExtendedBill) -> CheckResult:
    f = ["bill_month", "reading_date", "issue_date"]
    bm = _idx(_v(b, "bill_month"))
    dates = [(n, _idx(_v(b, n))) for n in ("reading_date", "issue_date")]
    dates = [(n, i) for n, i in dates if i is not None]
    if bm is None or not dates:
        return _skip("bill_month_consistent", "bill_month or dates null", f)
    bad = [n for n, i in dates if not (-1 <= i - bm <= 2)]
    if bad:
        return CheckResult("bill_month_consistent", False,
                           f"bill_month {_v(b, 'bill_month')} is far from {', '.join(bad)}", ["bill_month", *bad])
    return CheckResult("bill_month_consistent", True, "bill_month is close to the dates", f)


def check_history(b: ExtendedBill) -> CheckResult:
    f = ["history"]
    if len(b.history) < 2:
        return _skip("history_consecutive", "fewer than two history rows", f)
    idx = [_idx(h.month) for h in b.history]
    if None in idx:
        return _skip("history_consecutive", "a history month is null", f)
    steps = {y - x for x, y in zip(idx, idx[1:], strict=False)}
    ok = steps in ({1}, {-1})
    return CheckResult("history_consecutive", ok,
                       "months are consecutive" if ok else "months skip, repeat or are unordered", f)


def check_percentages(b: ExtendedBill) -> CheckResult:
    f = ["printed_percentages"]
    vals = [p.percent for p in b.printed_percentages]
    if not vals or None in vals:
        return _skip("percentages_sum", "no percentages or one is unreadable", f)
    s = sum(vals)
    return CheckResult("percentages_sum", 99.0 <= s <= 101.0, f"printed percentages add to {s:g}", f)


CHECKS: tuple[Callable[[ExtendedBill], CheckResult], ...] = (
    check_readings, check_charges, check_taxes, check_bill_total, check_payable_within,
    check_late_amount, check_dates, check_bill_month, check_history, check_percentages,
)


def run_checks(bill: ExtendedBill) -> list[CheckResult]:
    return [c(bill) for c in CHECKS]


def fields_failed(results: list[CheckResult]) -> set[str]:
    return {f for r in results if r.passed is False for f in r.fields}
