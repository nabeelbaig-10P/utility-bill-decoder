"""T6.7: trust banner, per-field badges and the 'Checks we ran' list."""
from __future__ import annotations

import streamlit as st

from app import i18n_bill  # noqa: F401
from app.i18n import STRINGS, rtl, t
from billdecoder.schema import BillResult

CHECKED = ("agreed", "math_resolved", "reread_resolved")


def badge(status: str | None) -> str:
    """Icon plus words, never colour alone."""
    if status in CHECKED:
        return t("badge.checked")
    if status == "uncertain":
        return t("badge.please_check")
    return t("badge.not_shown")


def badge_help(status: str | None) -> str:
    return t("tip.please_check") if status == "uncertain" else (
        t("tip.not_shown") if status not in CHECKED else t("badge.checked"))


def counts(field_status: dict[str, str]) -> tuple[int, int, int]:
    """(matched, uncertain, total) over the fields that are printed on the bill."""
    shown = [s for s in field_status.values() if s != "missing"]
    return (sum(s in CHECKED for s in shown), sum(s == "uncertain" for s in shown), len(shown))


def banner(result: BillResult) -> None:
    matched, uncertain, total = counts(result.field_status)
    text = t("trust.banner_ok", n=matched, total=total)
    if uncertain:
        st.warning(f"{text}\n\n{t('trust.banner_check', n=uncertain)}", icon="⚠️")
    else:
        st.success(text, icon="✅")
    st.caption(t("trust.based_only"))


def checks_expander(result: BillResult) -> None:
    with st.expander(t("trust.checks_title")):
        if not result.validation:
            st.write(t("trust.checks_none"))
        for c in result.validation:
            key = f"chk.{c.get('name')}"
            text = t(key) if key in STRINGS else t("chk.generic")
            passed = c.get("passed")
            kind = "trust.check_skip" if passed is None else ("trust.check_ok" if passed else "trust.check_bad")
            st.markdown(rtl(t(kind, text=text)), unsafe_allow_html=True)


def render(result: BillResult) -> None:
    banner(result)
    checks_expander(result)
