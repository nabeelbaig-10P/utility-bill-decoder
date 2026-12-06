"""Deterministic English answers. One renderer per intent; wording is fixed, numbers come from AnswerData."""
from __future__ import annotations

from typing import Any, Callable

from ..pii import scrub
from ..schema import ExtendedBill
from . import fmt
from .handlers import AnswerData, Intent
from .fmt import join_list, month_label as ML, money, num_units, pct

Renderer = Callable[[AnswerData, ExtendedBill], str]
RENDERERS: dict[Intent, Renderer] = {}


def renderer(intent: Intent) -> Callable[[Renderer], Renderer]:
    def deco(fn: Renderer) -> Renderer:
        RENDERERS[intent] = fn
        return fn
    return deco


def render(intent: Intent, data: AnswerData, bill: ExtendedBill) -> str:
    n = data.numbers
    if data.answer_kind == "not_available" and n.get("cannot"):
        out = f"Your bill doesn't show {data.missing[0]}, so I can't {n['cannot']}."
        if n.get("related"):
            out += f" {n['related']}"
    else:
        out = RENDERERS[intent](data, bill)
    return scrub(out)


def _est(text: str) -> str:
    return "Estimate: " + text


def _a1(v: float) -> str:
    return f"{v:,.1f}"


# ----------------------------------------------------------------------------- template questions

@renderer(Intent.net_metering_check)
def _q1(d: AnswerData, bill: ExtendedBill) -> str:
    n = d.numbers
    if n["net_metered"]:
        return ("This looks like a net-metered (solar) connection. "
                f"The bill shows: {'; '.join(n['evidence'])}.")
    out = ("This looks like a standard connection: the bill prints no net-metering text, no export or import "
           "register rows and no negative units")
    out += "." if n["no_history"] else " in the history shown."
    if n["no_history"]:
        out += " It also doesn't show a usage history, so negative units couldn't be checked."
    return out


@renderer(Intent.history_extremes)
def _q2(d: AnswerData, bill: ExtendedBill) -> str:
    n = d.numbers
    months = join_list([ML(m) for m in n["months"]])
    units = fmt.units(n["units"])
    if len(n["months"]) == 1:
        out = f"{months} had the highest units, at {units}."
    else:
        out = f"{months} tied for the highest units, at {units} each."
    out += f" That is the highest of the {n['n_months']} months printed ({n['span']})"
    note = n["current_note"]
    if note == "in_history":
        out += ", which include the current month."
    elif note == "higher":
        out += f", but this month's {fmt.units(n['current_units'])} is higher still."
    elif note == "not_higher":
        out += f"; this month's {fmt.units(n['current_units'])} is not higher."
    else:
        out += "."
    return out


@renderer(Intent.fpa_charge)
def _q3(d: AnswerData, bill: ExtendedBill) -> str:
    n = d.numbers
    month = ML(n["month"]) if n["month"] else None
    lines = n["lines"]
    if len(lines) <= 1:
        amount = n["total_text"]
        if month:
            return f"The fuel adjustment (FPA) is {amount}, for {month}."
        return f"The bill shows a fuel adjustment (FPA) of {amount} but doesn't print which month it relates to."
    listed = ", ".join(f"{x['label']} {x['text']}" for x in lines)
    out = f"The fuel adjustment lines total {n['total_text']} ({n['total_how']}): {listed}."
    return out + (f" They relate to {month}." if month else " The bill doesn't print which month they relate to.")


@renderer(Intent.late_payment)
def _q4(d: AnswerData, bill: ExtendedBill) -> str:
    n = d.numbers
    if n["computed"]:
        diff = n["diff"]
        if diff == 0:
            return (f"The bill adds no late payment surcharge: {n['after_text']} is payable after the due date "
                    f"and {n['within_text']} within it (computed as the difference).")
        return (f"If you pay after the due date you would pay {n['diff_text']} more: the bill shows "
                f"{n['after_text']} payable after the due date against {n['within_text']} within it "
                "(computed as that difference, since no separate surcharge line is printed).")
    parts = [f"{t['label']}{' (' + t['date'] + ')' if t['date'] else ''} {t['text']}" for t in n["tiers"]]
    out = f"The bill prints these late payment surcharges: {'; '.join(parts)}."
    if len(parts) > 1:
        out += f" The highest is {n['highest_text']}."
    if n.get("after_text") and n.get("within_text"):
        out += f" Payable after the due date is {n['after_text']}, against {n['within_text']} within it."
    return out


@renderer(Intent.compare_same_month_last_year)
def _q5(d: AnswerData, bill: ExtendedBill) -> str:
    n = d.numbers
    now, then, diff = n["now"], n["then"], n["diff"]
    where = f"{fmt.units(now)} in {ML(n['month'])} against {fmt.units(then)} in {ML(n['last_month'])}"
    if diff > 0:
        pc = f" ({pct(n['pct'])})" if n["pct"] is not None else ""
        return f"Yes, you are using more units than the same month last year: {where}, {num_units(diff)} more{pc}."
    if diff < 0:
        pc = f" ({pct(abs(n['pct']))})" if n["pct"] is not None else ""
        return f"No, you are using fewer units than the same month last year: {where}, {num_units(-diff)} fewer{pc}."
    return f"No, your usage is the same as the same month last year: {where}."


@renderer(Intent.history_average)
def _q6(d: AnswerData, bill: ExtendedBill) -> str:
    n = d.numbers
    a, b, cur = n["avg_prior"], n["avg_with"], n["current"]
    if a is None:
        return (f"The bill shows no earlier months, so the only figure is this month's {fmt.units(cur)}.")
    out = f"Your average is {_a1(a)} units a month over the {n['n_prior']} previous months printed"
    if cur is not None:
        diff = cur - a
        if round(abs(diff), 1) == 0:
            out += f", and this month's {fmt.units(cur)} is in line with it."
        else:
            rel = f"{pct(abs(diff) / a * 100)} " if a > 0 else ""
            gap = f"{_a1(abs(diff))} units" + (f" ({rel.strip()})" if rel else "")
            out += f", and this month's {fmt.units(cur)} is {gap} {'above' if diff > 0 else 'below'} it."
    else:
        out += "."
    if b is not None and cur is not None:
        out += (f" Including this month the average is {_a1(b)} units"
                + (", the same either way." if n["same"] else "."))
    return out


@renderer(Intent.summer_vs_winter)
def _q7(d: AnswerData, bill: ExtendedBill) -> str:
    n = d.numbers
    more = "more" if n["diff_avg"] >= 0 else "fewer"
    body = (f"you use about {_a1(abs(n['diff_avg']))} {more} units a month in summer than in winter "
            f"({_a1(n['summer_avg'])} against {_a1(n['winter_avg'])} a month on average), and "
            f"{num_units(abs(n['diff_total']))} {more} in total ({num_units(n['summer_total'])} against "
            f"{num_units(n['winter_total'])} units)")
    out = (_est(body[0].lower() + body[1:] + " over the months printed") if n["incomplete"]
           else body[0].upper() + body[1:])
    out = out.rstrip(".") + "."
    s, w = join_list([ML(m) for m in n["summer_months"]]), join_list([ML(m) for m in n["winter_months"]])
    return out + f" Summer months found: {s}; winter months found: {w}."


@renderer(Intent.payment_history_check)
def _q8(d: AnswerData, bill: ExtendedBill) -> str:
    n = d.numbers
    if n["all_paid"]:
        return (f"Yes, all {n['checked']} months with a billed amount show a payment equal to or above the bill "
                "(paid means a payment is printed that covers the bill).")
    bits = []
    for p in n["problems"]:
        if p["kind"] == "none":
            bits.append(f"{ML(p['month'])} shows no payment against a bill of {money(p['bill'])}")
        else:
            bits.append(f"{ML(p['month'])} shows {money(p['paid'])} paid against a bill of {money(p['bill'])}")
    if len(bits) > 4:
        bits = bits[:4] + [f"{len(bits) - 4} more months show the same kind of gap"]
    return (f"No, not every bill was paid in full in the {n['checked']} months checked: {'; '.join(bits)}. "
            "Paid means a payment covering the billed amount is printed.")


@renderer(Intent.trend_last_3_months)
def _q9(d: AnswerData, bill: ExtendedBill) -> str:
    n = d.numbers
    (m1, m2, m3), (a, b, c) = n["months"], n["units"]
    path = f"{fmt.units(a)} in {ML(m1)}, {num_units(b)} in {ML(m2)} and {num_units(c)} in {ML(m3)}"
    sign = lambda v: f"{'+' if v >= 0 else '-'}{num_units(abs(v))}"  # noqa: E731
    if n["overall"] == "up":
        head = f"Up: your units rose from {path}."
    elif n["overall"] == "down":
        head = f"Down: your units fell from {path}."
    else:
        first = "up" if n["d1"] > 0 else "down" if n["d1"] < 0 else "flat"
        second = "up" if n["d2"] > 0 else "down" if n["d2"] < 0 else "flat"
        head = f"Mixed: your units went {first} then {second} ({path})."
    net = n["net"]
    tail = (f" Month-to-month changes were {sign(n['d1'])} then {sign(n['d2'])}, "
            + (f"{num_units(abs(net))} {'more' if net > 0 else 'fewer'} overall." if net else "unchanged overall."))
    return head + tail


@renderer(Intent.forecast_next_month)
def _q10(d: AnswerData, bill: ExtendedBill) -> str:
    n = d.numbers
    if n["avg"] <= 0:
        return _est(f"the {n['n']} printed months ({n['span']}) average {fmt.num_units(n['avg'])} units, a figure pulled "
                    "below zero by negative (exported) units, so the bill doesn't support a meaningful next-month forecast.")
    when = f" next month ({ML(n['next_month'])})" if n["next_month"] else " next month"
    out = _est(f"about {round(n['avg'])} units{when}, the average of the {n['n']} printed months ({n['span']}) "
               "with no seasonal adjustment.")
    if n["last_year_units"] is not None:
        out += f" The same month last year ({ML(n['last_year_month'])}) was {fmt.units(n['last_year_units'])}."
    if n["negative_months"]:
        out += f" {n['negative_months']} of those months show negative (exported) units, which lowers the average."
    return out


@renderer(Intent.annual_budget)
def _q11(d: AnswerData, bill: ExtendedBill) -> str:
    n = d.numbers
    guide = " Tariffs, units used and the season change bills, so treat this as a guide."
    if n["source"] == "history":
        if n["monthly"] <= 0:
            return _est(f"the {n['n']} printed bill amounts average a credit of {money(abs(n['monthly']), computed=True)} "
                        f"a month, so the history doesn't point to an amount to set aside; this month's bill is "
                        f"{n['current'] or 'not shown'}." )
        return _est(f"set aside about {money(n['monthly'], computed=True)} a month ({money(n['yearly'], computed=True)} "
                    f"a year), the average of the {n['n']} monthly bill amounts printed in your history.") + guide
    return _est(f"set aside about {n['current']} a month ({money(n['yearly'], computed=True)} a year), using this "
                "month's bill as a typical month because the history shows no bill amounts.") + guide


@renderer(Intent.estimate_same_units)
def _q12(d: AnswerData, bill: ExtendedBill) -> str:
    n = d.numbers
    if n["by_amount"] is not None and n["by_amount"] < 0 and n["by_rate"] is None:
        return _est(f"last month's printed bill ({ML(n['month'])}) was a credit of {money(abs(n['by_amount']))}, "
                    "and last month's units can't be priced per unit, so no usable estimate can be made.")
    u, m = fmt.units(n["units"]), ML(n["month"])
    a, r = n["by_amount"], n["by_rate"]
    rate = f"this month's cost per unit ({money(n['cpu'], computed=True)})" if n["cpu"] is not None else ""
    if a is not None and r is not None:
        if n["same"]:
            return _est(f"roughly {money(a)}, the same by either method: last month's printed bill ({m}, {u}) "
                        f"and {rate} times those units.")
        return _est(f"roughly {money(a)} if it matches last month's printed bill ({m}, {u}), or about "
                    f"{money(r, computed=True)} using {rate} times those {u}. "
                    "Tariff, fixed charges and taxes can move the real bill.")
    if a is not None:
        return _est(f"roughly {money(a)}, last month's printed bill ({m}, {u}); the bill doesn't show enough to "
                    "work out a cost-per-unit reading.")
    return _est(f"roughly {money(r, computed=True)}, found by multiplying {rate} by last month's {u} ({m}); "
                "the history doesn't show last month's bill amount.")
