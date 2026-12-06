"""Level 2 handlers: pure `(bill, facts, params) -> AnswerData`. Wording lives in templates.py."""
from __future__ import annotations

import re
from enum import Enum
from typing import Any, Callable, Literal

from pydantic import BaseModel

from ..facts import Facts, Row, add_months, num, text
from ..normalize import parse_month
from ..schema import ExtendedBill
from . import fmt


class Intent(str, Enum):
    # the 12 template questions
    net_metering_check = "net_metering_check"
    history_extremes = "history_extremes"
    fpa_charge = "fpa_charge"
    late_payment = "late_payment"
    compare_same_month_last_year = "compare_same_month_last_year"
    history_average = "history_average"
    summer_vs_winter = "summer_vs_winter"
    payment_history_check = "payment_history_check"
    trend_last_3_months = "trend_last_3_months"
    forecast_next_month = "forecast_next_month"
    annual_budget = "annual_budget"
    estimate_same_units = "estimate_same_units"
    # free-form extras
    amount_to_pay = "amount_to_pay"
    due_date = "due_date"
    units_used = "units_used"
    meter_reading_check = "meter_reading_check"
    tax_total_and_share = "tax_total_and_share"
    charge_breakdown = "charge_breakdown"
    specific_line = "specific_line"
    history_count_threshold = "history_count_threshold"
    compare_previous_month = "compare_previous_month"
    cost_per_unit = "cost_per_unit"
    estimate_cost_for_units = "estimate_cost_for_units"
    estimate_savings = "estimate_savings"
    arrears_explained = "arrears_explained"
    tariff_and_load_explained = "tariff_and_load_explained"
    bill_summary = "bill_summary"
    why_bill_high = "why_bill_high"
    other = "other"


AnswerKind = Literal["exact", "estimate", "not_available", "partial"]


class AnswerData(BaseModel):
    answer_kind: AnswerKind
    numbers: dict[str, Any] = {}
    interpretation: str | None = None
    steps: list[str] = []
    missing: list[str] = []
    fields_used: list[str] = []


Handler = Callable[[ExtendedBill, Facts, dict[str, Any]], AnswerData]
HANDLERS: dict[Intent, Handler] = {}


def handler(intent: Intent) -> Callable[[Handler], Handler]:
    def deco(fn: Handler) -> Handler:
        HANDLERS[intent] = fn
        return fn
    return deco


def unavailable(missing: str, cannot: str, related: str | None = None, fields: list[str] | None = None,
                **numbers: Any) -> AnswerData:
    return AnswerData(answer_kind="not_available", missing=[missing], fields_used=fields or [],
                      numbers={"cannot": cannot, "related": related, **numbers})


# ----------------------------------------------------------------- shared helpers

def unit_rows(f: Facts) -> list[Row]:
    return [r for r in f.rows if r.units is not None]


def series(f: Facts) -> list[Row]:
    """History unit rows, plus this month's units as the newest point when the history stops earlier."""
    rows = unit_rows(f)
    if not f.current_in_history and f.current_units is not None:
        rows = rows + [Row(f.current_month, f.current_units, f.current_bill, None, True)]
    return rows


def span(rows: list[Row]) -> str:
    months = [r.month for r in rows if r.month]
    if not months:
        return ""
    return f"{fmt.month_label(months[0])} to {fmt.month_label(months[-1])}"


def current_label(f: Facts) -> str:
    return fmt.month_label(f.current_month) if f.current_month else "this month"


# ----------------------------------------------------------------- Q1

_NM_WORDS = re.compile(r"net[\s-]*meter|export|solar|import|net units", re.IGNORECASE)


@handler(Intent.net_metering_check)
def net_metering(bill: ExtendedBill, f: Facts, p: dict[str, Any]) -> AnswerData:
    evidence = [e.strip() for e in bill.net_metering_evidence if e.strip()]
    used = ["net_metering_evidence"] if evidence else []
    labels = [x.label_as_printed for x in bill.charges + bill.taxes if x.label_as_printed]
    labels += [x.label for x in bill.other_printed_amounts if x.label]
    for lab in labels:
        if _NM_WORDS.search(lab) and lab not in evidence:
            evidence.append(f"a printed line labelled '{lab}'")
            used.append("charges")
    neg = [r for r in f.rows if r.units is not None and r.units < 0]
    if neg:
        shown = ", ".join(f"{fmt.month_label(r.month)} ({fmt.num_units(r.units)})" for r in neg[:3])  # type: ignore[arg-type]
        more = f" and {len(neg) - 3} more" if len(neg) > 3 else ""
        evidence.append(f"negative units in the history: {shown}{more}")
        used.append("history.units")
    if f.current_units is not None and f.current_units < 0:
        evidence.append(f"negative units consumed this month ({fmt.num_units(f.current_units)})")
        used.append("units_consumed")
    net = bool(evidence)
    no_history = not f.rows
    return AnswerData(
        answer_kind="partial" if (not net and no_history) else "exact",
        numbers={"net_metered": net, "evidence": evidence, "no_history": no_history},
        steps=[f"evidence items found: {len(evidence)}", f"history months checked for negative units: {len(f.rows)}"],
        fields_used=used or ["net_metering_evidence", "history.units"],
        missing=["a usage history to check for negative units"] if no_history and not net else [])


# ----------------------------------------------------------------- Q2

@handler(Intent.history_extremes)
def history_extremes(bill: ExtendedBill, f: Facts, p: dict[str, Any]) -> AnswerData:
    rows = unit_rows(f)
    if not rows:
        return unavailable("a usage history", "say which month used the most units", fields=["history.units"])
    top = max(r.units for r in rows)  # type: ignore[type-var]
    tied = [r.month for r in rows if r.units == top]
    cur_note = None
    if f.current_in_history:
        cur_note = "in_history"
    elif f.current_units is not None:
        cur_note = "higher" if f.current_units > top else "not_higher"
    return AnswerData(answer_kind="exact", fields_used=["history.month", "history.units"],
                      numbers={"units": top, "months": tied, "n_months": len(rows), "span": span(rows),
                               "current_note": cur_note, "current_units": f.current_units,
                               "current_month": f.current_month},
                      steps=[f"max of {len(rows)} printed months = {top:g}"])


# ----------------------------------------------------------------- Q3

_MONTH_IN_LABEL = re.compile(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*[-\s/']*(\d{2,4})\b",
                             re.IGNORECASE)


def fpa_month(bill: ExtendedBill, labels: list[str]) -> str | None:
    if bill.fpa_month_raw:
        m = parse_month(bill.fpa_month_raw)
        if m:
            return m
        m2 = _MONTH_IN_LABEL.search(bill.fpa_month_raw)
        if m2:
            return parse_month(f"{m2.group(1)}-{m2.group(2)}")
    for lab in labels:
        m2 = _MONTH_IN_LABEL.search(lab)
        if m2 and (m := parse_month(f"{m2.group(1)}-{m2.group(2)}")):
            return m
    return None


@handler(Intent.fpa_charge)
def fpa_charge(bill: ExtendedBill, f: Facts, p: dict[str, Any]) -> AnswerData:
    lines = [c for c in bill.charges if c.type == "fpa" and num(c.amount) is not None]
    printed_total = num(bill.total_fpa)
    if not lines and printed_total is None:
        return unavailable("a fuel adjustment (FPA/FCA) charge", "give an amount or month",
                           fields=["charges", "total_fpa"])
    entries = [{"label": c.label_as_printed or "FPA", "text": fmt.pmoney(c.amount), "value": num(c.amount)}
               for c in lines]
    month = fpa_month(bill, [c.label_as_printed or "" for c in lines])
    if printed_total is not None:
        total, how = printed_total, "printed"
        total_text = fmt.pmoney(bill.total_fpa)  # type: ignore[arg-type]
    else:
        total = sum(e["value"] for e in entries)
        how = "computed"
        total_text = fmt.money(total, computed=True)
    return AnswerData(answer_kind="exact", fields_used=["charges.fpa", "total_fpa", "fpa_month_raw"],
                      numbers={"lines": entries, "total_text": total_text, "total_how": how, "month": month},
                      steps=[f"FPA total {how}: {total_text}"])


# ----------------------------------------------------------------- Q4

@handler(Intent.late_payment)
def late_payment(bill: ExtendedBill, f: Facts, p: dict[str, Any]) -> AnswerData:
    tiers = [{"label": x.label or "Late payment surcharge", "text": fmt.pmoney(x.amount), "value": num(x.amount),
              "date": x.date_raw} for x in bill.late_payment_lines if num(x.amount) is not None]
    within, after = num(bill.payable_within_due_date), num(bill.payable_after_due_date)
    if tiers:
        top = max(tiers, key=lambda t: t["value"])
        extra = fmt.money(after - within, computed=True) if within is not None and after is not None else None
        return AnswerData(answer_kind="exact", fields_used=["late_payment_lines"],
                          numbers={"tiers": tiers, "highest_text": top["text"], "computed": False,
                                   "extra_text": extra,
                                   "within_text": fmt.pmoney(bill.payable_within_due_date),
                                   "after_text": fmt.pmoney(bill.payable_after_due_date)},
                          steps=[f"{len(tiers)} printed surcharge lines; highest {top['text']}"])
    if within is None or after is None:
        related = (f"It does show {fmt.pmoney(bill.payable_within_due_date)} payable within the due date."
                   if within is not None else None)
        return unavailable("the amount payable after the due date" if after is None
                           else "the amount payable within the due date",
                           "work out the late payment surcharge", related=related,
                           fields=["payable_within_due_date", "payable_after_due_date"])
    diff = after - within
    return AnswerData(answer_kind="exact", fields_used=["payable_within_due_date", "payable_after_due_date"],
                      numbers={"tiers": [], "computed": True, "diff_text": fmt.money(diff, computed=True),
                               "diff": diff, "within_text": fmt.pmoney(bill.payable_within_due_date),
                               "after_text": fmt.pmoney(bill.payable_after_due_date)},
                      steps=[f"{after:g} (after) - {within:g} (within) = {diff:g}"])


# ----------------------------------------------------------------- Q5

@handler(Intent.compare_same_month_last_year)
def same_month_last_year(bill: ExtendedBill, f: Facts, p: dict[str, Any]) -> AnswerData:
    shown = f"The history shows {len(f.rows)} months ({span(f.rows)})." if f.rows else None
    if f.current_units is None:
        return unavailable("this month's units", "compare with last year", related=shown,
                           fields=["units_consumed"])
    month = f.current_month or (f.rows[-1].month if f.current_in_history and f.rows else None)
    if month is None:
        return unavailable("which month this bill is for", "compare with the same month last year",
                           fields=["bill_month"])
    last = add_months(month, -12)
    row = next((r for r in f.prior_rows if r.month == last and r.units is not None), None)
    if row is None:
        return unavailable(f"{fmt.month_label(last)} in its history", "compare with the same month last year",
                           related=shown, fields=["history.month", "history.units"], month=month)
    diff = f.current_units - row.units  # type: ignore[operator]
    pct = (diff / row.units * 100) if row.units else None
    return AnswerData(answer_kind="exact", fields_used=["units_consumed", "history.units"],
                      numbers={"month": month, "last_month": last, "now": f.current_units,
                               "then": row.units, "diff": diff, "pct": pct},
                      steps=[f"{f.current_units:g} - {row.units:g} = {diff:g}"])


# ----------------------------------------------------------------- Q6

@handler(Intent.history_average)
def history_average(bill: ExtendedBill, f: Facts, p: dict[str, Any]) -> AnswerData:
    if f.avg_units_prior.value is None and f.avg_units_with_current.value is None:
        return unavailable("a usage history or this month's units", "work out an average",
                           fields=["history.units", "units_consumed"])
    prior_n = len([r for r in f.prior_rows if r.units is not None])
    a, b = f.avg_units_prior.value, f.avg_units_with_current.value
    same = a is not None and b is not None and round(a, 1) == round(b, 1)
    return AnswerData(answer_kind="exact", fields_used=["history.units", "units_consumed"],
                      numbers={"avg_prior": a, "avg_with": b, "same": same, "n_prior": prior_n,
                               "current": f.current_units, "current_in_history": f.current_in_history},
                      steps=f.avg_units_prior.steps + f.avg_units_with_current.steps)


# ----------------------------------------------------------------- Q7

SUMMER, WINTER = ("06", "07", "08"), ("12", "01", "02")


def _season(rows: list[Row], months: tuple[str, ...]) -> list[Row]:
    return [r for r in rows if r.month and r.month[5:7] in months]


@handler(Intent.summer_vs_winter)
def summer_vs_winter(bill: ExtendedBill, f: Facts, p: dict[str, Any]) -> AnswerData:
    rows = unit_rows(f)
    summer, winter = _season(rows, SUMMER), _season(rows, WINTER)
    if not summer or not winter:
        lacking = "summer (June-August)" if not summer else "winter (December-February)"
        have = (f"The history covers {span(rows)}." if rows else None)
        return unavailable(f"any {lacking} months in its history", "compare summer with winter", related=have,
                           fields=["history.month", "history.units"])
    st, wt = sum(r.units for r in summer), sum(r.units for r in winter)  # type: ignore[misc]
    sa, wa = st / len(summer), wt / len(winter)
    incomplete = len(summer) < 3 or len(winter) < 3
    return AnswerData(
        answer_kind="estimate" if incomplete else "exact", fields_used=["history.month", "history.units"],
        numbers={"summer_months": [r.month for r in summer], "winter_months": [r.month for r in winter],
                 "summer_total": st, "winter_total": wt, "summer_avg": sa, "winter_avg": wa,
                 "diff_total": st - wt, "diff_avg": sa - wa, "incomplete": incomplete},
        interpretation="Only the months printed on the bill are compared.",
        steps=[f"summer {st:g} / {len(summer)} = {sa:.2f}", f"winter {wt:g} / {len(winter)} = {wa:.2f}"])


# ----------------------------------------------------------------- Q8

@handler(Intent.payment_history_check)
def payment_history(bill: ExtendedBill, f: Facts, p: dict[str, Any]) -> AnswerData:
    rows = [r for r in f.prior_rows if r.bill is not None]
    if not any(r.payment is not None for r in f.rows):
        return unavailable("a payment column in its history", "say whether every bill was paid",
                           related=f"It does show {len(f.rows)} months of units." if f.rows else None,
                           fields=["history.payment"])
    problems: list[dict[str, Any]] = []
    for r in rows:
        if r.bill is None or r.bill <= 0:
            continue
        paid = r.payment or 0
        if paid <= 0:
            problems.append({"month": r.month, "bill": r.bill, "paid": 0, "kind": "none"})
        elif paid + 1 < r.bill:
            problems.append({"month": r.month, "bill": r.bill, "paid": paid, "kind": "partial"})
    return AnswerData(answer_kind="exact", fields_used=["history.bill_amount", "history.payment"],
                      numbers={"checked": len([r for r in rows if r.bill and r.bill > 0]), "problems": problems,
                               "all_paid": not problems},
                      interpretation="Paid means a payment equal to or above the billed amount is printed.",
                      steps=[f"{len(rows)} months with a billed amount checked"])


# ----------------------------------------------------------------- Q9

@handler(Intent.trend_last_3_months)
def trend_last_3(bill: ExtendedBill, f: Facts, p: dict[str, Any]) -> AnswerData:
    s = series(f)
    if len(s) < 3:
        return unavailable("at least three months of units", "describe the last three months' trend",
                           related=(f"It shows {len(s)} month(s) of units." if s else None),
                           fields=["history.units"])
    last = s[-3:]
    a, b, c = (r.units for r in last)
    d1, d2 = b - a, c - b  # type: ignore[operator]
    if d1 > 0 and d2 > 0:
        overall = "up"
    elif d1 < 0 and d2 < 0:
        overall = "down"
    else:
        overall = "mixed"
    net = c - a  # type: ignore[operator]
    return AnswerData(answer_kind="exact", fields_used=["history.units", "units_consumed"],
                      numbers={"months": [r.month for r in last], "units": [a, b, c], "d1": d1, "d2": d2,
                               "overall": overall, "net": net,
                               "includes_current": last[-1].is_current},
                      steps=[f"{b:g} - {a:g} = {d1:g}", f"{c:g} - {b:g} = {d2:g}"])


# ----------------------------------------------------------------- Q10

@handler(Intent.forecast_next_month)
def forecast(bill: ExtendedBill, f: Facts, p: dict[str, Any]) -> AnswerData:
    s = series(f)
    if not s:
        return unavailable("a usage history", "forecast next month's units", fields=["history.units"])
    avg = sum(r.units for r in s) / len(s)  # type: ignore[misc]
    last_month = f.current_month if f.current_month else s[-1].month
    nxt = add_months(last_month, 1) if last_month else None
    year_ago = add_months(nxt, -12) if nxt else None
    ly = next((r for r in s if r.month == year_ago), None)
    neg = [r.month for r in s if r.units < 0]  # type: ignore[operator]
    return AnswerData(answer_kind="estimate", fields_used=["history.units"],
                      numbers={"avg": avg, "n": len(s), "span": span(s), "next_month": nxt,
                               "last_year_month": year_ago, "last_year_units": ly.units if ly else None,
                               "negative_months": len(neg)},
                      interpretation="Average of the printed months; no seasonal adjustment.",
                      steps=[f"average of {len(s)} printed months = {avg:.2f}"])


# ----------------------------------------------------------------- Q11

@handler(Intent.annual_budget)
def annual_budget(bill: ExtendedBill, f: Facts, p: dict[str, Any]) -> AnswerData:
    bills = [r for r in f.rows if r.bill is not None]
    if bills:
        avg = f.avg_bill_history.value
        return AnswerData(answer_kind="estimate", fields_used=["history.bill_amount"],
                          numbers={"source": "history", "monthly": avg, "n": len(bills), "yearly": avg * 12,
                                   "current": fmt.pmoney(bill.current_bill)},
                          interpretation="Average of the printed monthly bill amounts.",
                          steps=f.avg_bill_history.steps + [f"{avg:.2f} x 12 = {avg * 12:.2f}"])
    if f.current_bill is not None:
        return AnswerData(answer_kind="estimate", fields_used=["current_bill"],
                          numbers={"source": "current", "monthly": f.current_bill, "yearly": f.current_bill * 12,
                                   "current": fmt.pmoney(bill.current_bill)},
                          interpretation="The history shows no bill amounts, so this month's bill stands in for a typical month.",
                          steps=[f"{f.current_bill:g} x 12 = {f.current_bill * 12:g}"])
    return unavailable("any monthly bill amounts or a current bill amount", "suggest a monthly amount to set aside",
                       fields=["history.bill_amount", "current_bill"])


# ----------------------------------------------------------------- Q12

@handler(Intent.estimate_same_units)
def same_units(bill: ExtendedBill, f: Facts, p: dict[str, Any]) -> AnswerData:
    prev = f.prior_rows[-1] if f.prior_rows else None
    if prev is None or prev.units is None:
        return unavailable("last month's units in its history", "estimate a bill for the same units as last month",
                           related=(f"It does show a cost of {fmt.money(f.cost_per_unit.value, computed=True)} per unit "
                                    f"this month ({fmt.pmoney(bill.current_bill)} for {fmt.units(f.current_units)})."
                                    if f.cost_per_unit.value is not None and f.current_units is not None else None),
                           fields=["history.units"])
    by_amount = prev.bill
    cpu = f.cost_per_unit.value
    by_rate = cpu * prev.units if cpu is not None and prev.units > 0 else None
    if by_amount is None and by_rate is None:
        return unavailable("last month's bill amount or this month's bill and units",
                           "estimate a bill for the same units as last month",
                           related=f"Last month's units were {fmt.units(prev.units)}.", fields=["history"])
    return AnswerData(answer_kind="estimate", fields_used=["history.units", "history.bill_amount", "current_bill",
                                                            "units_consumed"],
                      numbers={"month": prev.month, "units": prev.units, "by_amount": by_amount,
                               "by_rate": by_rate, "cpu": cpu, "same": by_amount is not None and by_rate is not None
                               and round(by_amount, 2) == round(by_rate, 2)},
                      interpretation="Last month means the month before the current bill in the history.",
                      steps=f.cost_per_unit.steps + ([f"{cpu:.4f} x {prev.units:g} = {by_rate:.2f}"] if by_rate else []))


# =================================================================== free-form extras

def _p(bill: ExtendedBill, name: str) -> str | None:
    return fmt.pmoney(getattr(bill, name))


def _lc(label: str) -> str:
    """Lower-case Title Case labels for use inside a sentence; keep acronyms such as MUCT."""
    words = label.replace("(", " ").replace(")", " ").split()
    return label if any(w.isupper() and len(w) > 1 for w in words) else label.lower()


def _label(item: Any) -> str:
    names = {"gst": "sales tax", "electricity_duty": "electricity duty", "income_tax": "income tax",
             "municipal_tax": "municipal tax", "other_tax": "other tax", "fpa": "fuel price adjustment (FPA)",
             "quarterly_adjustment": "quarterly adjustment", "meter_rent": "meter rent"}
    return _lc(item.label_as_printed) if item.label_as_printed else names.get(item.type, item.type.replace("_", " "))


@handler(Intent.amount_to_pay)
def amount_to_pay(bill: ExtendedBill, f: Facts, p: dict[str, Any]) -> AnswerData:
    within, after = _p(bill, "payable_within_due_date"), _p(bill, "payable_after_due_date")
    cur = _p(bill, "current_bill")
    if within is None and cur is None:
        return unavailable("an amount payable", "say how much to pay",
                           fields=["payable_within_due_date", "current_bill"])
    return AnswerData(answer_kind="exact", fields_used=["payable_within_due_date", "payable_after_due_date",
                                                        "current_bill", "due_date"],
                      numbers={"within": within, "after": after, "current": cur,
                               "due": text(bill.due_date)})


@handler(Intent.due_date)
def due_date(bill: ExtendedBill, f: Facts, p: dict[str, Any]) -> AnswerData:
    due = text(bill.due_date)
    if not due:
        return unavailable("a due date", "say when the bill is due", fields=["due_date"])
    return AnswerData(answer_kind="exact", fields_used=["due_date", "payable_after_due_date"],
                      numbers={"due": due, "within": _p(bill, "payable_within_due_date"),
                               "after": _p(bill, "payable_after_due_date")})


@handler(Intent.units_used)
def units_used(bill: ExtendedBill, f: Facts, p: dict[str, Any]) -> AnswerData:
    if f.current_units is None:
        return unavailable("the units used this month", "say how many units you used",
                           fields=["units_consumed"])
    return AnswerData(answer_kind="exact", fields_used=["units_consumed", "previous_reading", "current_reading"],
                      numbers={"units": f.current_units, "prev": num(bill.previous_reading),
                               "cur": num(bill.current_reading), "month": f.current_month})


@handler(Intent.meter_reading_check)
def meter_reading_check(bill: ExtendedBill, f: Facts, p: dict[str, Any]) -> AnswerData:
    prev, cur = num(bill.previous_reading), num(bill.current_reading)
    if prev is None or cur is None or f.current_units is None:
        return unavailable("both meter readings and the units consumed", "check the readings against the units",
                           fields=["previous_reading", "current_reading", "units_consumed"])
    diff = cur - prev
    mult = num(bill.meter_multiplier) if bill.meter_multiplier else None
    scaled = diff * mult if mult not in (None, 0, 1) else diff
    return AnswerData(answer_kind="exact", fields_used=["previous_reading", "current_reading", "units_consumed"],
                      numbers={"prev": prev, "cur": cur, "diff": diff, "units": f.current_units,
                               "mult": mult if mult not in (None, 1) else None, "scaled": scaled,
                               "match": round(scaled, 2) == round(f.current_units, 2)},
                      steps=[f"{cur:g} - {prev:g} = {diff:g}"])


@handler(Intent.tax_total_and_share)
def tax_total_and_share(bill: ExtendedBill, f: Facts, p: dict[str, Any]) -> AnswerData:
    if f.tax_total.value is None:
        return unavailable("any tax lines or a total for taxes", "work out how much of the bill is taxes",
                           fields=["taxes", "total_taxes"])
    if bill.total_taxes.value is not None and not isinstance(bill.total_taxes.value, str):
        total_text = fmt.pmoney(bill.total_taxes)
    else:
        total_text = fmt.money(f.tax_total.value, computed=True)
    lines = sorted((t for t in bill.taxes if num(t.amount) is not None), key=lambda t: -num(t.amount))  # type: ignore[arg-type,operator]
    pcts = [(x.label or "", x.percent) for x in bill.printed_percentages if x.percent is not None]
    return AnswerData(answer_kind="exact" if f.current_bill is not None else "partial",
                      fields_used=["taxes", "total_taxes", "current_bill", "printed_percentages"],
                      numbers={"total": total_text, "share": f.tax_share_pct.value, "current": _p(bill, "current_bill"),
                               "printed": [{"label": a, "percent": b} for a, b in pcts],
                               "lines": [{"label": _label(t), "text": fmt.pmoney(t.amount)} for t in lines]},
                      steps=f.tax_total.steps + f.tax_share_pct.steps)


@handler(Intent.charge_breakdown)
def charge_breakdown(bill: ExtendedBill, f: Facts, p: dict[str, Any]) -> AnswerData:
    lines = [c for c in bill.charges if num(c.amount) is not None]
    if not lines:
        return unavailable("itemised charges", "break the bill down", fields=["charges"])
    return AnswerData(answer_kind="exact", fields_used=["charges", "total_charges", "taxes", "total_taxes"],
                      numbers={"lines": [{"label": _label(c), "text": fmt.pmoney(c.amount)} for c in lines],
                               "total_charges": _p(bill, "total_charges"), "total_taxes": _p(bill, "total_taxes"),
                               "current": _p(bill, "current_bill")})


@handler(Intent.specific_line)
def specific_line(bill: ExtendedBill, f: Facts, p: dict[str, Any]) -> AnswerData:
    q = str(p.get("label") or p.get("type") or "").strip().lower()
    found = [x for x in bill.charges + bill.taxes if num(x.amount) is not None and q and
             (q in (x.label_as_printed or "").lower() or q == x.type or q in _label(x).lower())]
    if not found:
        return unavailable(f"a line matching '{q or 'that'}'", "tell you that amount",
                           fields=["charges", "taxes"])
    return AnswerData(answer_kind="exact", fields_used=["charges", "taxes"],
                      numbers={"lines": [{"label": _label(x), "text": fmt.pmoney(x.amount)} for x in found]})


@handler(Intent.history_count_threshold)
def history_count_threshold(bill: ExtendedBill, f: Facts, p: dict[str, Any]) -> AnswerData:
    t = p.get("threshold")
    if not isinstance(t, (int, float)):
        return unavailable("a threshold in your question", "count months", fields=["history.units"])
    below = str(p.get("direction", "above")).lower() in ("below", "under", "less")
    test = (lambda u: u < t) if below else (lambda u: u > t)
    prior = [r for r in f.prior_rows if r.units is not None]
    if not prior:
        return unavailable("a usage history", "count months", fields=["history.units"])
    hits = [r for r in prior if test(r.units)]  # type: ignore[arg-type]
    cur = f.current_units
    cur_hit = cur is not None and test(cur)
    return AnswerData(answer_kind="exact", fields_used=["history.units", "units_consumed"],
                      numbers={"threshold": t, "below": below, "n_prior": len(prior),
                               "hits": [{"month": r.month, "units": r.units} for r in hits],
                               "current": cur, "current_hit": cur_hit},
                      steps=[f"{len(hits)} of {len(prior)} previous months {'below' if below else 'above'} {t:g}"])


@handler(Intent.compare_previous_month)
def compare_previous_month(bill: ExtendedBill, f: Facts, p: dict[str, Any]) -> AnswerData:
    prev = f.prior_rows[-1] if f.prior_rows else None
    if prev is None or prev.units is None or f.current_units is None:
        return unavailable("last month's units in its history", "compare with last month",
                           fields=["history.units", "units_consumed"])
    diff = f.current_units - prev.units
    return AnswerData(answer_kind="exact", fields_used=["history.units", "history.bill_amount", "units_consumed"],
                      numbers={"now": f.current_units, "then": prev.units, "month": prev.month, "diff": diff,
                               "pct": diff / prev.units * 100 if prev.units > 0 else None,
                               "bill_now": _p(bill, "current_bill"),
                               "bill_then": fmt.money(prev.bill) if prev.bill is not None else None})


@handler(Intent.cost_per_unit)
def cost_per_unit(bill: ExtendedBill, f: Facts, p: dict[str, Any]) -> AnswerData:
    if f.cost_per_unit.value is None:
        return unavailable("both the current bill and the units used", "work out a cost per unit",
                           fields=["current_bill", "units_consumed"])
    energy = [c for c in bill.charges if c.type == "energy" and num(c.amount) is not None]
    e_cpu = None
    if energy and f.current_units:
        e_cpu = sum(num(c.amount) for c in energy) / f.current_units  # type: ignore[misc]
    return AnswerData(answer_kind="exact", fields_used=["current_bill", "units_consumed", "charges.energy"],
                      numbers={"cpu": f.cost_per_unit.value, "bill": _p(bill, "current_bill"),
                               "units": f.current_units, "energy_cpu": e_cpu},
                      steps=f.cost_per_unit.steps)


def _cpu_estimate(bill: ExtendedBill, f: Facts, p: dict[str, Any], key: str, cannot: str, ask: str) -> AnswerData | tuple:
    n = p.get(key)
    if not isinstance(n, (int, float)):
        return unavailable(ask, cannot, fields=[])
    if f.cost_per_unit.value is None:
        return unavailable("both the current bill and the units used", cannot, fields=["current_bill", "units_consumed"])
    return (n, f.cost_per_unit.value)


@handler(Intent.estimate_cost_for_units)
def estimate_cost_for_units(bill: ExtendedBill, f: Facts, p: dict[str, Any]) -> AnswerData:
    r = _cpu_estimate(bill, f, p, "units", "estimate a cost", "how many units you have in mind")
    if isinstance(r, AnswerData):
        return r
    n, cpu = r
    return AnswerData(answer_kind="estimate", fields_used=["current_bill", "units_consumed"],
                      numbers={"units": n, "cpu": cpu, "cost": n * cpu},
                      interpretation="This month's average cost per unit applied to the units asked about.",
                      steps=f.cost_per_unit.steps + [f"{n:g} x {cpu:.4f} = {n * cpu:.2f}"])


@handler(Intent.estimate_savings)
def estimate_savings(bill: ExtendedBill, f: Facts, p: dict[str, Any]) -> AnswerData:
    q = dict(p)
    if "units_reduction" not in q and isinstance(q.get("units"), (int, float)):
        q["units_reduction"] = q["units"]  # the router passes the number of units as "units"
    if "units_reduction" not in q and isinstance(q.get("percent"), (int, float)) and f.current_units:
        q["units_reduction"] = f.current_units * q["percent"] / 100
    r = _cpu_estimate(bill, f, q, "units_reduction", "estimate savings", "how many units you want to save")
    if isinstance(r, AnswerData):
        return r
    n, cpu = r
    return AnswerData(answer_kind="estimate", fields_used=["current_bill", "units_consumed"],
                      numbers={"units": n, "cpu": cpu, "saving": n * cpu},
                      interpretation="This month's average cost per unit applied to the units saved.",
                      steps=f.cost_per_unit.steps + [f"{n:g} x {cpu:.4f} = {n * cpu:.2f}"])


@handler(Intent.arrears_explained)
def arrears_explained(bill: ExtendedBill, f: Facts, p: dict[str, Any]) -> AnswerData:
    a = num(bill.arrears)
    if a is None:
        return unavailable("an arrears amount", "explain arrears", fields=["arrears"])
    cur = f.current_bill
    return AnswerData(answer_kind="exact", fields_used=["arrears", "current_bill", "payable_within_due_date"],
                      numbers={"arrears": _p(bill, "arrears"), "credit": a < 0,
                               "abs_text": fmt.money(abs(a), bill.arrears.raw.lstrip("-") if bill.arrears.raw else None),
                               "current": _p(bill, "current_bill"), "within": _p(bill, "payable_within_due_date"),
                               "sum": fmt.money(cur + a, computed=True) if cur is not None else None})


@handler(Intent.tariff_and_load_explained)
def tariff_and_load(bill: ExtendedBill, f: Facts, p: dict[str, Any]) -> AnswerData:
    tariff, load = text(bill.tariff), num(bill.sanctioned_load_kw)
    if not tariff and load is None:
        return unavailable("a tariff or a sanctioned load", "explain them", fields=["tariff", "sanctioned_load_kw"])
    return AnswerData(answer_kind="partial", fields_used=["tariff", "sanctioned_load_kw"],
                      numbers={"tariff": tariff, "load": fmt.num_units(load) if load is not None else None},
                      missing=["an explanation of what the tariff code or load means"])


@handler(Intent.bill_summary)
def bill_summary(bill: ExtendedBill, f: Facts, p: dict[str, Any]) -> AnswerData:
    if f.current_bill is None and f.current_units is None:
        return unavailable("the bill amount or the units used", "summarise the bill",
                           fields=["current_bill", "units_consumed"])
    return AnswerData(answer_kind="exact", fields_used=["bill_month", "current_bill", "units_consumed", "due_date",
                                                        "taxes"],
                      numbers={"month": f.current_month, "bill": _p(bill, "current_bill"), "units": f.current_units,
                               "due": text(bill.due_date), "within": _p(bill, "payable_within_due_date"),
                               "tax_share": f.tax_share_pct.value, "tax_total": fmt.money(f.tax_total.value, computed=True)
                               if f.tax_total.value is not None else None})


@handler(Intent.why_bill_high)
def why_bill_high(bill: ExtendedBill, f: Facts, p: dict[str, Any]) -> AnswerData:
    if f.current_units is None and f.current_bill is None:
        return unavailable("this month's bill or units", "say why the bill is high",
                           fields=["current_bill", "units_consumed"])
    prev = f.prior_rows[-1] if f.prior_rows else None
    avg = f.avg_units_prior.value
    return AnswerData(answer_kind="exact", fields_used=["units_consumed", "history.units", "taxes", "arrears"],
                      numbers={"units": f.current_units, "prev_units": prev.units if prev else None,
                               "prev_month": prev.month if prev else None, "avg": avg,
                               "bill": _p(bill, "current_bill"),
                               "prev_bill": fmt.money(prev.bill) if prev and prev.bill is not None else None,
                               "tax_share": f.tax_share_pct.value,
                               "arrears": _p(bill, "arrears") if (num(bill.arrears) or 0) > 0 else None})


@handler(Intent.other)
def other(bill: ExtendedBill, f: Facts, p: dict[str, Any]) -> AnswerData:
    return unavailable("that information", "answer it from the bill alone")
