"""Deterministic English answers. One renderer per intent; wording is fixed, numbers come from AnswerData."""
from __future__ import annotations

from typing import Any, Callable

from ..pii import scrub
from ..schema import ExtendedBill
from . import fmt
from .handlers import AnswerData, Intent
from .fmt import date_label as DL, join_list, month_label as ML, money, num_units, pct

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
    def _when(t: dict) -> str:
        date = (t["date"] or "").strip()
        return f" ({date})" if date and date.lower() not in (t["label"] or "").lower() else ""

    parts = [f"{t['label']}{_when(t)} {t['text']}" for t in n["tiers"]]
    out = f"The bill prints these late payment amounts: {'; '.join(parts)}."
    if len(parts) > 1:
        out += f" The highest is {n['highest_text']}."
    if n.get("after_text") and n.get("within_text"):
        extra = f", so {n['extra_text']} more" if n.get("extra_text") else ""
        out += f" Payable after the due date is {n['after_text']}, against {n['within_text']} within it{extra}."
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
        extra = len(bits) - 4
        tail = "1 more month shows" if extra == 1 else f"{extra} more months show"
        bits = bits[:4] + [f"{tail} the same kind of gap"]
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


# ----------------------------------------------------------------------------- free-form extras

_WORDS = ["None", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten"]


def _word(n: int, cap: bool = True) -> str:
    w = _WORDS[n] if n < len(_WORDS) else str(n)
    return w if cap else w.lower()


@renderer(Intent.amount_to_pay)
def _amount(d: AnswerData, bill: ExtendedBill) -> str:
    n = d.numbers
    due = f" by {DL(n['due'])}" if n["due"] else ""
    if n["within"]:
        out = f"You pay {n['within']} if you pay{due}"
        out += f" (the current bill is {n['current']})." if n["current"] else "."
    else:
        out = f"The current bill is {n['current']}; the bill doesn't show a separate amount payable by the due date."
    if n["after"]:
        out += f" After the due date it is {n['after']}."
    return out


@renderer(Intent.due_date)
def _due(d: AnswerData, bill: ExtendedBill) -> str:
    n = d.numbers
    out = f"Your bill is due on {DL(n['due'])}."
    if n["within"] and n["after"]:
        out += f" Pay {n['within']} by then, or {n['after']} after it."
    return out


@renderer(Intent.units_used)
def _units(d: AnswerData, bill: ExtendedBill) -> str:
    n = d.numbers
    out = f"You used {fmt.units(n['units'])}" + (f" in {ML(n['month'])}" if n["month"] else " this month")
    if n["prev"] is not None and n["cur"] is not None:
        out += f", with the meter reading going from {n['prev']:,} to {n['cur']:,}"
    return out + "."


@renderer(Intent.meter_reading_check)
def _meter(d: AnswerData, bill: ExtendedBill) -> str:
    n = d.numbers
    read = f"The meter reading went from {n['prev']:,} to {n['cur']:,}, a difference of {num_units(n['diff'])}"
    if n["mult"]:
        read += f", or {num_units(n['scaled'])} with the printed multiplier of {n['mult']:g}"
    if n["match"]:
        return f"{read}, which matches the {fmt.units(n['units'])} printed on the bill."
    return (f"{read}, which doesn't match the {fmt.units(n['units'])} printed on the bill. "
            "The bill doesn't show why they differ.")


@renderer(Intent.tax_total_and_share)
def _tax(d: AnswerData, bill: ExtendedBill) -> str:
    n = d.numbers
    if n["share"] is not None:
        out = (f"Taxes and duties total {n['total']} out of your current bill of {n['current']}, "
               f"or about {pct(n['share'])}.")
    else:
        out = f"Taxes and duties total {n['total']}; the bill doesn't show a current bill amount to compare with."
    if n["printed"]:
        out += " The bill shows a split of " + join_list(
            [f"{fmt.printed_pct(x['percent'])} {x['label']}".strip() for x in n["printed"]]) + "."
    if n["lines"]:
        out += " The tax lines are " + join_list([f"{x['label']} ({x['text']})" for x in n["lines"]]) + "."
    return out


def _capped(items: list[str], cap: int = 8) -> str:
    if len(items) > cap:
        items = items[:cap] + [f"{len(items) - cap} more lines"]
    return ", ".join(items)


@renderer(Intent.charge_breakdown)
def _breakdown(d: AnswerData, bill: ExtendedBill) -> str:
    n = d.numbers
    out = "The charges are " + _capped([f"{x['label']} {x['text']}" for x in n["lines"]]) + "."
    parts = []
    if n["total_charges"]:
        parts.append(f"charges total {n['total_charges']}")
    if n["total_taxes"]:
        parts.append(f"taxes total {n['total_taxes']}")
    if n["current"]:
        parts.append(f"the current bill is {n['current']}")
    return out + (" As printed, " + join_list(parts) + "." if parts else "")


@renderer(Intent.specific_line)
def _line(d: AnswerData, bill: ExtendedBill) -> str:
    return "The bill shows " + join_list([f"{x['label']} at {x['text']}" for x in d.numbers["lines"]]) + "."


@renderer(Intent.history_count_threshold)
def _count(d: AnswerData, bill: ExtendedBill) -> str:
    n = d.numbers
    k, total = len(n["hits"]), n["n_prior"]
    word = "below" if n["below"] else "exceeded"
    thr = f"{fmt.num_units(n['threshold'])} units"
    tail = word if n["below"] else "exceeded"
    if k == 0:
        out = f"None of the {total} previous months {tail} {thr}."
    else:
        listed = join_list([f"{ML(h['month'])} ({fmt.num_units(h['units'])})" for h in n["hits"]])
        out = f"{_word(k)} of the {total} previous months {tail} {thr}: {listed}."
    cur = n["current"]
    if cur is None:
        return out
    verb = "used" if True else ""
    if n["current_hit"]:
        return out + (f" The current month used {fmt.units(cur)}, so including it the count is {_word(k + 1, False)}.")
    return out + (f" The current month used {fmt.units(cur)}, so the count is {_word(k, False)} whether or not "
                  "the current month is included.")


@renderer(Intent.compare_previous_month)
def _prev(d: AnswerData, bill: ExtendedBill) -> str:
    n = d.numbers
    diff = n["diff"]
    where = f"{fmt.units(n['now'])} this month against {fmt.units(n['then'])} in {ML(n['month'])}"
    if diff == 0:
        out = f"Your usage is unchanged: {where}."
    else:
        pc = f" ({pct(abs(n['pct']))})" if n["pct"] is not None else ""
        out = f"You used {fmt.units(abs(diff))} {'more' if diff > 0 else 'fewer'}{pc}: {where}."
    if n["bill_then"] and n["bill_now"]:
        out += f" The bill was {n['bill_now']} against {n['bill_then']}."
    return out


@renderer(Intent.cost_per_unit)
def _cpu(d: AnswerData, bill: ExtendedBill) -> str:
    n = d.numbers
    out = (f"Your bill works out to about {money(n['cpu'], computed=True)} per unit ({n['bill']} for "
           f"{fmt.units(n['units'])}), computed as the current bill divided by units, so it includes fixed charges "
           "and taxes.")
    if n["energy_cpu"] is not None:
        out += f" The energy lines alone come to about {money(n['energy_cpu'], computed=True)} per unit (computed)."
    return out


@renderer(Intent.estimate_cost_for_units)
def _cost_units(d: AnswerData, bill: ExtendedBill) -> str:
    n = d.numbers
    return _est(f"roughly {money(n['cost'], computed=True)} for {fmt.units(n['units'])}, using this month's average of "
                f"{money(n['cpu'], computed=True)} per unit (current bill divided by units). Tariffs and fixed "
                "charges can change the real bill.")


@renderer(Intent.estimate_savings)
def _savings(d: AnswerData, bill: ExtendedBill) -> str:
    n = d.numbers
    return _est(f"using {fmt.units(n['units'])} less would save roughly {money(n['saving'], computed=True)}, at this "
                f"month's average of {money(n['cpu'], computed=True)} per unit (current bill divided by units).")


@renderer(Intent.arrears_explained)
def _arrears(d: AnswerData, bill: ExtendedBill) -> str:
    n = d.numbers
    if n["credit"]:
        out = f"The bill shows arrears of {n['arrears']}, which is a credit of {n['abs_text']} carried over from before."
    else:
        out = f"The bill shows arrears of {n['arrears']}, an amount carried over from before this month."
    if n["current"] and n["sum"]:
        out += f" The current bill is {n['current']}, so the current bill plus arrears is {n['sum']} (computed)"
        out += f", against {n['within']} printed as payable within the due date." if n["within"] else "."
    return out


@renderer(Intent.tariff_and_load_explained)
def _tariff(d: AnswerData, bill: ExtendedBill) -> str:
    n = d.numbers
    parts = []
    if n["tariff"]:
        parts.append(f"your tariff is {n['tariff']}")
    if n["load"]:
        parts.append(f"your sanctioned load is {n['load']} kW")
    sent = join_list(parts)
    return (sent[0].upper() + sent[1:] + ", as printed on the bill. The bill doesn't explain what "
            "the tariff code or the load means, so I can't say more from the bill alone.")


@renderer(Intent.bill_summary)
def _summary(d: AnswerData, bill: ExtendedBill) -> str:
    n = d.numbers
    head = f"Your {ML(n['month'])} bill" if n["month"] else "Your bill"
    bits = [x for x in (f"is {n['bill']}" if n["bill"] else None,
                        f"for {fmt.units(n['units'])}" if n["units"] is not None else None) if x]
    out = f"{head} {' '.join(bits)}."
    if n["due"]:
        out += f" It is due on {DL(n['due'])}" + (f", and {n['within']} is payable by then." if n["within"] else ".")
    if n["tax_share"] is not None:
        out += f" Taxes are {n['tax_total']}, about {pct(n['tax_share'])} of the bill."
    return out


@renderer(Intent.why_bill_high)
def _why(d: AnswerData, bill: ExtendedBill) -> str:
    n = d.numbers
    out = f"This month's bill is {n['bill'] or 'not shown'}"
    out += f" for {fmt.units(n['units'])}." if n["units"] is not None else "."
    cmp: list[str] = []
    if n["units"] is not None and n["prev_units"] is not None:
        diff = n["units"] - n["prev_units"]
        cmp.append(f"{num_units(abs(diff))} {'more' if diff > 0 else 'fewer' if diff < 0 else 'the same'}"
                   f" than {ML(n['prev_month'])}'s {fmt.units(n['prev_units'])}".replace("the same than", "the same as"))
    if n["units"] is not None and n["avg"] is not None:
        diff = n["units"] - n["avg"]
        cmp.append(f"{_a1(abs(diff))} units {'above' if diff > 0 else 'below'} your {_a1(n['avg'])}-unit monthly average")
    if cmp:
        out += " Your usage is " + join_list(cmp) + "."
    if n["prev_bill"] and n["bill"]:
        out += f" Last month's bill was {n['prev_bill']}."
    extras = []
    if n["arrears"]:
        extras.append(f"it includes arrears of {n['arrears']} on the bill")
    if n["tax_share"] is not None:
        extras.append(f"taxes are about {pct(n['tax_share'])} of it")
    if extras and len(out.split(". ")) < 4:
        out += " " + join_list(extras)[0].upper() + join_list(extras)[1:] + "."
    return out


@renderer(Intent.other)
def _other(d: AnswerData, bill: ExtendedBill) -> str:
    return "Your bill doesn't show that information, so I can't answer it from the bill alone."
