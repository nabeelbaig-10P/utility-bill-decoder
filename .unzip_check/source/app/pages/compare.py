"""Page: Compare Bills. Two slots (sample or upload), read once each, side-by-side cards."""
from __future__ import annotations

import hashlib
import html
from collections.abc import Callable

import streamlit as st

from app import i18n_bill, i18n_compare  # noqa: F401
from app import format as fmt
from app.components import errors, progress, upload
from app.i18n import rtl, t
from billdecoder.errors import BillDecoderError
from billdecoder.schema import BillResult

SLOTS = ("a", "b")
_ARROW = {1: "↑", -1: "↓", 0: "="}


def cost_per_unit(l1: dict) -> float | None:
    """Estimate: this month's bill divided by units used (None when either is missing)."""
    cur, units = l1.get("current_bill"), l1.get("units_consumed")
    if cur is None or not units:
        return None
    return round(cur / units, 2)


def _delta(a: float | None, b: float | None) -> float | None:
    return None if a is None or b is None else round(b - a, 2)


def _sign(d: float) -> int:
    return (d > 0) - (d < 0)


def _diff_line(d: float | None, fmt_amount: Callable[[float], str], less_key: str) -> str:
    """Arrow plus words for 'B compared with A'. Plain words when it can't be compared."""
    if d is None:
        return t("cmp.cannot_compare")
    s = _sign(d)
    if s == 0:
        return f"{_ARROW[0]} {t('cmp.same')}"
    key = "cmp.more" if s > 0 else less_key
    return f"{_ARROW[s]} {t(key, amount=fmt_amount(abs(d)))}"


def summary(a: dict, b: dict) -> str:
    pay_d = _delta(a.get("payable_within_due_date"), b.get("payable_within_due_date"))
    units_d = _delta(a.get("units_consumed"), b.get("units_consumed"))
    pay = units = None
    if pay_d is not None:
        pay = (t("cmp.s_pay_same") if pay_d == 0 else
               t("cmp.s_pay_more" if pay_d > 0 else "cmp.s_pay_less", amount=fmt.money(abs(pay_d))))
    if units_d is not None:
        units = (t("cmp.s_units_same") if units_d == 0 else
                 t("cmp.s_units_more" if units_d > 0 else "cmp.s_units_fewer", amount=fmt.units(abs(units_d))))
    if pay and units:
        return t("cmp.summary_both", pay=pay, units=units)
    if pay:
        return t("cmp.summary_pay", pay=pay)
    if units:
        return t("cmp.summary_units", units=units)
    return t("cmp.summary_none")


def _store() -> tuple[dict, dict, dict, dict]:
    ss = st.session_state
    return (ss.setdefault("uploads", {}), ss.setdefault("results", {}), ss.setdefault("errors", {}),
            ss.setdefault("cmp_sha", {}))


def _provider(path) -> str:
    return upload._provider_label(path)


def _slot(slot: str, uploads: dict, shas: dict) -> None:
    samples = upload.sample_files()
    with st.container(border=True):
        st.markdown(rtl(f"**{t('cmp.bill_' + slot)}**"), unsafe_allow_html=True)
        sel = st.selectbox(t("cmp.pick_label"), options=list(range(len(samples))), index=None,
                           format_func=lambda i: t("cmp.sample_name", provider=_provider(samples[i])),
                           placeholder=t("cmp.pick_ph"), help=t("cmp.pick_help"), key=f"cmp_sample_{slot}")
        up = st.file_uploader(t("cmp.upload_label"), type=upload.ACCEPTED, help=t("cmp.upload_help"),
                              key=f"cmp_up_{slot}")
    picked = None
    if up is not None:
        picked = (up.getvalue(), up.name)
    elif sel is not None:
        picked = (samples[sel].read_bytes(), samples[sel].name)
    if picked:
        sha = hashlib.sha256(picked[0]).hexdigest()
        uploads[sha] = picked
        shas[slot] = sha


def _read(sha: str, uploads: dict, results: dict, errs: dict) -> None:
    if sha in results or sha in errs:
        return
    data, name = uploads[sha]
    try:
        results[sha] = progress.read_with_progress(data, name)
    except BillDecoderError as e:
        errs[sha] = e


def _retry(sha: str) -> None:
    st.session_state.setdefault("errors", {}).pop(sha, None)


def _row(label_key: str, tip_key: str, va: str, vb: str, diff: str) -> None:
    ca, cb = st.columns(2)
    ca.metric(f"{t(label_key)} · {t('cmp.bill_a')}", va, help=t(tip_key))
    cb.metric(f"{t(label_key)} · {t('cmp.bill_b')}", vb, help=t(tip_key))
    st.markdown(rtl(f"**{html.escape(diff, quote=False)}**"), unsafe_allow_html=True)


def _cards(a: BillResult, b: BillResult) -> None:
    la, lb = a.level1, b.level1
    st.subheader(t("cmp.results"))
    st.markdown(rtl(html.escape(summary(la, lb), quote=False)), unsafe_allow_html=True)
    rows = (
        ("payable_within_due_date", "cmp.pay", "cmp.tip_pay", fmt.money, "cmp.less"),
        ("units_consumed", "cmp.units", "cmp.tip_units", fmt.units, "cmp.fewer"),
        ("total_taxes", "cmp.taxes", "cmp.tip_taxes", fmt.money, "cmp.less"),
    )
    for field, label, tip, show, less_key in rows:
        _row(label, tip, show(la.get(field)), show(lb.get(field)),
             _diff_line(_delta(la.get(field), lb.get(field)), show, less_key))
    ca, cb = cost_per_unit(la), cost_per_unit(lb)
    _row("cmp.cpu", "cmp.tip_cpu", fmt.money(ca), fmt.money(cb), _diff_line(_delta(ca, cb), fmt.money, "cmp.less"))
    st.caption(t("cmp.cpu_how"))


def render() -> None:
    uploads, results, errs, shas = _store()
    st.markdown(rtl(f"<h1>{t('cmp.title')}</h1>"), unsafe_allow_html=True)
    st.caption(t("cmp.intro"))
    for slot in SLOTS:
        _slot(slot, uploads, shas)
    chosen = [shas.get(s) for s in SLOTS]
    if not all(chosen):
        st.info(t("cmp.need_both"), icon="ℹ️")
        return
    for sha in chosen:
        _read(sha, uploads, results, errs)
    failed = [s for s in chosen if s in errs]
    if failed:  # one error box at a time (its action button has a fixed key)
        sha = failed[0]
        errors.render(errs[sha], on_retry=lambda: _retry(sha), on_reset=errors.reset_session)
        return
    _cards(results[chosen[0]], results[chosen[1]])
