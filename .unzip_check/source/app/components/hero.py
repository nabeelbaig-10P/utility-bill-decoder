"""T6.5: 'Pay Rs X by DATE' card, metric tiles and plain summary sentence."""
from __future__ import annotations

import html
from datetime import date

import streamlit as st

from app import i18n_bill  # noqa: F401
from app import format as fmt
from app.i18n import rtl, t
from billdecoder.schema import BillResult


def _days_left(due_iso: str | None, today: date) -> int | None:
    try:
        return (date.fromisoformat(due_iso) - today).days if due_iso else None
    except (ValueError, TypeError):
        return None


def due_chip(due_iso: str | None, today: date | None = None) -> str | None:
    days = _days_left(due_iso, today or date.today())
    if days is None:
        return None
    if days < 0:
        return t("hero.due_was", date=fmt.date_short(due_iso))
    if days == 0:
        return t("hero.due_today")
    return t("hero.day_left") if days == 1 else t("hero.days_left", n=days)


def headline(l1: dict) -> str:
    pay, due = l1.get("payable_within_due_date"), l1.get("due_date")
    if pay is None:
        return t("hero.pay_unknown")
    if due is None:
        return t("hero.pay_only", amount=fmt.money_whole(pay))
    return t("hero.pay_by", amount=fmt.money_whole(pay), date=fmt.date_short(due))


def after_due_line(l1: dict) -> str | None:
    pay, late = l1.get("payable_within_due_date"), l1.get("payable_after_due_date")
    if late is None:
        return None
    if pay is None:
        return t("hero.after_only", amount=fmt.money_whole(late))
    return t("hero.after_due", amount=fmt.money_whole(late), diff=fmt.money_whole(round(late - pay, 2)))


def summary(l1: dict) -> str:
    parts = []
    if l1.get("units_consumed") is not None:
        parts.append(t("hero.summary_units", units=fmt.units(l1["units_consumed"])))
    cur, tax = l1.get("current_bill"), l1.get("total_taxes")
    if cur and tax is not None:
        parts.append(t("hero.summary_taxes", pct=f"{tax / cur * 100:.1f}"))
    return " ".join(parts)


def _money_or_credit(x: float | None) -> str:
    if x is not None and x < 0:
        return t("hero.credit", amount=fmt.money(x))
    return fmt.money(x)


def render(result: BillResult, today: date | None = None) -> None:
    l1 = result.level1
    pay = l1.get("payable_within_due_date")
    exact = html.escape(fmt.money(pay)) if pay is not None else ""
    with st.container(border=True):
        st.markdown(rtl(f'<div class="pay-hero" title="{exact}" style="font-size:1.6rem;font-weight:700">'
                        f'{html.escape(headline(l1))}</div>'), unsafe_allow_html=True)
        line = after_due_line(l1)
        if line:
            st.markdown(rtl(html.escape(line)), unsafe_allow_html=True)
        chip = due_chip(l1.get("due_date"), today)
        if chip:
            st.markdown(rtl(f"**⏰ {html.escape(chip)}**"), unsafe_allow_html=True)
    tiles = [
        ("metric.units", fmt.units(l1.get("units_consumed")), "tip.units"),
        ("metric.this_month", fmt.money(l1.get("current_bill")), "tip.this_month"),
        ("metric.arrears", _money_or_credit(l1.get("arrears")), "tip.arrears"),
        ("metric.taxes", fmt.money(l1.get("total_taxes")), "tip.taxes"),
    ]
    for row in (tiles[:2], tiles[2:]):
        for col, (label, value, tip) in zip(st.columns(2), row):
            col.metric(t(label), value, help=t(tip))
    text = summary(l1)
    if text:
        st.markdown(rtl(html.escape(text)), unsafe_allow_html=True)
