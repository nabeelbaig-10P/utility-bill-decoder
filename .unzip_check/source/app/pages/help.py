"""Help page: FAQ, how it works, notes for the person installing the app."""
from __future__ import annotations

import streamlit as st

from app import i18n_judges  # noqa: F401  (registers the copy)
from app.i18n import rtl, t

_FAQ = range(1, 9)
_STEPS = range(1, 5)


def render() -> None:
    st.markdown(rtl(f"## {t('help.title')}"), unsafe_allow_html=True)
    st.markdown(rtl(f"### {t('hp.faq_title')}"), unsafe_allow_html=True)
    for i in _FAQ:
        with st.expander(t(f"hp.q{i}")):
            st.markdown(rtl(t(f"hp.a{i}")), unsafe_allow_html=True)
    st.markdown(rtl(f"### {t('hp.how_title')}"), unsafe_allow_html=True)
    for i in _STEPS:
        with st.container(border=True):
            st.markdown(rtl(t(f"hp.step{i}")), unsafe_allow_html=True)
    st.markdown(rtl(f"### {t('hp.install_title')}"), unsafe_allow_html=True)
    st.markdown(rtl(t("hp.install_keys")), unsafe_allow_html=True)
    st.markdown(rtl(t("hp.install_run")), unsafe_allow_html=True)
    st.code(t("hp.install_cmds"), language="bash")
    st.markdown(rtl(t("hp.install_doctor")), unsafe_allow_html=True)
    st.code(t("hp.install_doctor_cmd"), language="bash")
    st.caption(t("hp.install_more"))
