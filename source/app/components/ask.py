"""T6.9 ask about your bill: suggested question buttons, free text, chat bubbles, per-bill history."""
from __future__ import annotations

import streamlit as st

from app.i18n import get_lang, t
from billdecoder import pipeline
from billdecoder.errors import BillDecoderError
from billdecoder.schema import Answer, BillResult

_PILLS = ("ask.q_tax", "ask.q_late", "ask.q_units", "ask.q_higher", "ask.q_fpa", "ask.q_average")


def _chat(sha: str) -> list[dict]:
    return st.session_state.setdefault(f"chat_{sha}", [])


def _error_text(exc: Exception) -> str:
    from app.i18n import STRINGS
    key = f"err.{type(exc).__name__}"
    if key in STRINGS:
        return t(key)
    return t("err.generic")


def _answer(result: BillResult, entry: dict) -> None:
    try:
        with st.spinner(t("ask.thinking")):
            entry["answer"] = pipeline.answer_question(result, entry["q"])
        entry["error"] = None
    except (BillDecoderError, Exception) as exc:  # noqa: BLE001 - the UI must never crash on a failed answer
        entry["error"] = _error_text(exc)


def _show_answer(a: Answer) -> None:
    st.markdown(a.text)
    if a.answer_kind == "estimate":
        st.badge(t("ask.estimate"), icon=":material/calculate:", color="orange", help=t("ask.estimate_help"))
    with st.expander(t("ask.how")):
        if a.steps:
            st.markdown("\n".join(f"{i}. {s}" for i, s in enumerate(a.steps, 1)))
        else:
            st.markdown(t("ask.no_steps"))
    st.caption(t("trust.based_only"))


def render(result: BillResult) -> None:
    sha = result.image_sha
    history = _chat(sha)
    st.header(t("ask.title"))
    if get_lang() == "ur":
        st.caption(t("ur_note"))
    st.caption(t("ask.suggested"))

    asked: str | None = None
    for key in _PILLS:
        if st.button(t(key), key=f"pill_{sha}_{key}", use_container_width=True):
            asked = t(key)
    typed = st.chat_input(t("ph.question"), key=f"input_{sha}")
    asked = typed or asked
    if asked:
        history.append({"q": asked, "answer": None, "error": None})

    retry = None
    for i, entry in enumerate(history):
        with st.chat_message("user"):
            st.markdown(entry["q"])
        with st.chat_message("assistant"):
            if entry["answer"] is None and entry["error"] is None:
                _answer(result, entry)
            if entry["error"]:
                st.error(entry["error"])
                if st.button(t("btn.try_again"), key=f"retry_{sha}_{i}"):
                    retry = entry
            else:
                _show_answer(entry["answer"])
    if retry is not None:
        retry["error"] = None
        retry["answer"] = None
        st.rerun()
