"""T6.8 usage history: bar chart of printed months with this month highlighted and an average line."""
from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from app import format as fmt
from app.i18n import t
from billdecoder import facts as facts_mod
from billdecoder.schema import BillResult

_PRIMARY, _MUTED = "#0F766E", "#94A3B8"


def _short(month: str | None) -> str:
    full = fmt.month_label(month)
    parts = full.split()
    return f"{parts[0][:3]} {parts[1][-2:]}" if len(parts) == 2 else str(full)


def _frame(rows: list[facts_mod.Row]) -> pd.DataFrame:
    this_m, earlier = t("history.this_month"), t("history.earlier")
    return pd.DataFrame([{
        "month": _short(r.month), "units": r.units,
        "bill": fmt.money(r.bill), "kind": this_m if r.is_current else earlier,
    } for r in rows if r.units is not None])


def _chart(df: pd.DataFrame, avg: float | None) -> alt.Chart | alt.LayerChart:
    order = list(df["month"])
    kinds = [t("history.this_month"), t("history.earlier")]
    bars = alt.Chart(df).mark_bar().encode(
        x=alt.X("month:N", sort=order, title=t("history.axis_month"), axis=alt.Axis(labelAngle=-45)),
        y=alt.Y("units:Q", title=t("history.axis_units")),
        color=alt.Color("kind:N", title=t("history.axis_kind"),
                        scale=alt.Scale(domain=kinds, range=[_PRIMARY, _MUTED]),
                        legend=alt.Legend(orient="bottom")),
        tooltip=[alt.Tooltip("month:N", title=t("history.axis_month")),
                 alt.Tooltip("units:Q", title=t("history.axis_units")),
                 alt.Tooltip("bill:N", title=t("history.tip_bill"))])
    layers = [bars]
    if avg is not None:
        avg_df = pd.DataFrame({"avg": [avg], "label": [f"{t('history.avg_label')}: {avg:.0f}"]})
        layers.append(alt.Chart(avg_df).mark_rule(color="#B45309", strokeDash=[6, 4], size=2)
                      .encode(y="avg:Q", tooltip=alt.Tooltip("label:N", title=t("history.avg_label"))))
    return alt.layer(*layers).properties(height=240)


def render(result: BillResult) -> None:
    st.header(t("history.title"))
    f = facts_mod.compute(result.extended)
    df = _frame(f.rows)
    if df.empty:
        st.info(t("history.none"))
        return
    avg = f.avg_units_with_current.value
    st.altair_chart(_chart(df, avg), use_container_width=True)
    top = max((r for r in f.rows if r.units is not None), key=lambda r: r.units)  # type: ignore[arg-type,return-value]
    st.markdown(t("history.summary", month=fmt.month_label(top.month), units=fmt.units(top.units),
                  avg=fmt.units(round(avg)) if avg is not None else fmt.not_shown()))
