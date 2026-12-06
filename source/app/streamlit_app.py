"""Bill Helper entry point: page config, theme, language switch, navigation."""
import os
import sys
from pathlib import Path

_SOURCE = str(Path(__file__).resolve().parent.parent)
if _SOURCE not in sys.path:
    sys.path.insert(0, _SOURCE)

import streamlit as st  # noqa: E402

try:  # st.secrets raises when there is no secrets file
    for _k, _v in dict(st.secrets).items():
        if isinstance(_v, str):
            os.environ.setdefault(_k, _v)
except Exception:  # noqa: BLE001
    pass

from app.i18n import LANG_OPTIONS, t  # noqa: E402
from app import i18n_compare  # noqa: E402,F401
from app.pages import compare, create_results, help as help_page, my_bill  # noqa: E402

st.set_page_config(page_title="Bill Helper", page_icon="⚡", layout="centered",
                   initial_sidebar_state="collapsed")


def _inject_css() -> None:
    css = (Path(__file__).parent / "theme.css").read_text(encoding="utf-8")
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def _on_lang_change() -> None:
    choice = st.session_state.get("lang_choice")
    if choice in LANG_OPTIONS:
        st.session_state["lang"] = choice


def _language_switch() -> None:
    st.session_state.setdefault("lang", "en")
    st.session_state["lang_choice"] = st.session_state["lang"]
    _, right = st.columns([3, 2])
    with right:
        st.segmented_control(
            "lang", options=list(LANG_OPTIONS), format_func=LANG_OPTIONS.get,
            key="lang_choice", label_visibility="collapsed", on_change=_on_lang_change,
        )


def main() -> None:
    _inject_css()
    _language_switch()
    pages = {
        t("nav.section_main"): [
            st.Page(my_bill.render, title=t("nav.my_bill"), icon="⚡", url_path="my-bill", default=True),
            st.Page(compare.render, title=t("nav.compare"), icon="⚖️", url_path="compare"),
            st.Page(help_page.render, title=t("nav.help"), icon="❓", url_path="help"),
        ],
        t("nav.section_judges"): [
            st.Page(create_results.render, title=t("nav.create_results"), icon="📁", url_path="create-results"),
        ],
    }
    st.navigation(pages, position="top").run()


main()
