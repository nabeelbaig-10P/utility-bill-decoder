"""Shared placeholder body for pages that other tasks fill in."""
from __future__ import annotations

import streamlit as st

from app.i18n import rtl, t


def show(title_key: str) -> None:
    st.markdown(rtl(f"## {t(title_key)}"), unsafe_allow_html=True)
    st.caption(t("placeholder.page"))
