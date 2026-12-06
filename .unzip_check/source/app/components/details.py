"""T6.6 details: meter readings, 'what you're paying for', charge and tax rows, all-details expander."""
from __future__ import annotations

import json
from typing import Any

import altair as alt
import pandas as pd
import streamlit as st

from app import format as fmt
from app import glossary
from app.i18n import get_lang, t
from billdecoder import level1
from billdecoder.facts import num
from billdecoder.schema import BillResult, ExtendedBill, LineItem

_OK = {"agreed", "math_resolved", "reread_resolved"}
_TAX_TYPES = {"gst", "electricity_duty", "income_tax", "municipal_tax", "other_tax"}
_CHART_COLORS = ["#0F766E", "#B45309", "#475569"]


def _badge(status: str | None) -> str:
    """Icon plus words, never colour alone. Private fallback until components/trust.py lands."""
    if status in _OK:
        return t("badge.checked")
    if status == "uncertain":
        return t("badge.please_check")
    if status == "missing":
        return t("badge.not_shown")
    return ""


def _plain_name(item: LineItem) -> str:
    return t(f"type.{item.type}")


def _is_credit(item: LineItem) -> bool:
    v = num(item.amount)
    return v is not None and v < 0


def _amount_md(item: LineItem) -> str:
    v = num(item.amount)
    if v is None:
        return fmt.not_shown()
    if v < 0:
        return f":green[**{t('details.credit_line', amount=fmt.money(v))}**]"
    return f"**{fmt.money(v)}**"


def _readings(bill: ExtendedBill) -> None:
    prev, cur, used = num(bill.previous_reading), num(bill.current_reading), num(bill.units_consumed)
    if prev is None and cur is None:
        return
    with st.container(border=True):
        st.subheader(t("details.readings"))
        shown_units = cur - prev if prev is not None and cur is not None else used
        st.markdown(t("details.readings_line", prev=f"{prev:,g}" if prev is not None else fmt.not_shown(),
                      cur=f"{cur:,g}" if cur is not None else fmt.not_shown(),
                      units=fmt.units(shown_units)))
        if prev is not None and cur is not None and used is not None:
            if abs((cur - prev) - used) <= 1:
                st.markdown(t("details.readings_ok", units=fmt.units(used)))
            else:
                st.warning(t("details.readings_diff"))


def _parts(bill: ExtendedBill) -> list[tuple[str, float]]:
    energy = sum(v for c in bill.charges if c.type == "energy" and (v := num(c.amount)) is not None and v > 0)
    other = sum(v for c in bill.charges if c.type != "energy" and (v := num(c.amount)) is not None and v > 0)
    taxes = sum(v for c in bill.taxes if (v := num(c.amount)) is not None and v > 0)
    parts = [(t("details.energy"), energy), (t("details.other_charges"), other), (t("metric.taxes"), taxes)]
    return [(n, v) for n, v in parts if v > 0]


def _paying_chart(parts: list[tuple[str, float]]) -> alt.Chart:
    start = 0.0
    rows = []
    for name, v in parts:
        rows.append({"name": name, "start": start, "end": start + v, "amount": fmt.money(v), "row": ""})
        start += v
    names = [n for n, _ in parts]
    return (alt.Chart(pd.DataFrame(rows))
            .mark_bar(size=70)
            .encode(x=alt.X("start:Q", title=t("details.axis_amount"), axis=alt.Axis(labels=False, ticks=False)), x2="end:Q",
                    y=alt.Y("row:N", axis=None),
                    color=alt.Color("name:N", title=t("details.axis_category"),
                                    scale=alt.Scale(domain=names, range=_CHART_COLORS[:len(names)]),
                                    legend=alt.Legend(orient="bottom", direction="vertical")),
                    tooltip=[alt.Tooltip("name:N", title=t("details.axis_category")),
                             alt.Tooltip("amount:N", title=t("details.axis_amount"))])
            .properties(height=230))


def _paying_for(bill: ExtendedBill) -> None:
    with st.container(border=True):
        st.subheader(t("details.paying_for"))
        parts = _parts(bill)
        if not parts:
            st.caption(t("details.no_lines"))
            return
        st.altair_chart(_paying_chart(parts), use_container_width=True)
        for name, v in parts:
            st.markdown(t("details.legend_line", name=name, amount=f"**{fmt.money(v)}**"))


def _rows(title: str, items: list[LineItem], kind: str, total_key: str, total: Any, uid: str) -> None:
    with st.container(border=True):
        st.subheader(title)
        if not items:
            st.caption(t("details.no_lines"))
        for i, item in enumerate(items):
            plain = _plain_name(item)
            printed = item.label_as_printed
            head = f"**{printed}** · {plain}" if printed and printed.strip().lower() != plain.lower() else f"**{plain}**"
            left, right = st.columns([5, 1])
            with left:
                st.markdown(f"{head}  \n{_amount_md(item)}")
            with right:
                with st.popover("ⓘ", help=t("details.info"), key=f"info_{uid}_{kind}_{i}"):
                    st.markdown(glossary.explain(kind, item.type, get_lang()))
        st.markdown(f"**{t(total_key)}**: **{fmt.money(num(total))}**")


def _value_text(key: str, value: Any) -> str:
    if value is None:
        return fmt.not_shown()
    if key in ("bill_month",):
        return fmt.month_label(value)
    if key.endswith("_date"):
        return fmt.date_short(value)
    if key == "units_consumed":
        return fmt.units(value)
    if key == "sanctioned_load_kw":
        return f"{value:g} kW"
    if key in ("previous_reading", "current_reading"):
        return f"{value:,g}"
    if key == "provider":
        return {"KE": "K-Electric", "LESCO": "LESCO", "IESCO": "IESCO"}.get(value, str(value))
    if isinstance(value, (int, float)):
        return fmt.money(value)
    return str(value)


def _all_details(result: BillResult) -> None:
    data = result.level1 or level1.project(result.extended)
    status = result.field_status
    with st.expander(t("details.show_all")):
        for key, value in data.items():
            label = t(f"field.{key}")
            if key in ("charges", "taxes"):
                st.markdown(f"**{label}**")
                if not value:
                    st.markdown(f" {fmt.not_shown()}")
                for e in value:
                    st.markdown(f" {t('type.' + e['type'])}: {fmt.money(e['amount'])}")
                continue
            badge = _badge(status.get(key))
            st.markdown(f"**{label}**: {_value_text(key, value)}" + (f" · {badge}" if badge else ""))
        st.download_button(t("btn.download"), json.dumps(data, ensure_ascii=False, indent=2),
                           file_name=t("details.file_name"), mime="application/json",
                           help=t("details.download_help"), key=f"dl_{result.image_sha}",
                           use_container_width=True)
        with st.expander(t("details.technical")):
            st.json(data)


def render(result: BillResult) -> None:
    bill = result.extended
    uid = result.image_sha
    st.header(t("details.title"))
    _readings(bill)
    _paying_for(bill)
    _rows(t("details.charges"), list(bill.charges), "charge", "details.total_charges", bill.total_charges, uid)
    _rows(t("details.taxes"), list(bill.taxes), "tax", "details.total_taxes", bill.total_taxes, uid)
    _all_details(result)
