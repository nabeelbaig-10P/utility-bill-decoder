"""T6.10: friendly error states, partial-read banner, start-over button."""
from __future__ import annotations

from collections.abc import Callable

import streamlit as st

from app import i18n_bill  # noqa: F401
from app.i18n import STRINGS, t
from billdecoder.errors import BillDecoderError
from billdecoder.schema import BillResult

CORE_FIELDS = ("payable_within_due_date", "due_date", "units_consumed", "current_bill")


def message_for(err: BillDecoderError) -> str:
    for cls in type(err).__mro__:
        key = f"err.{cls.__name__}"
        if key in STRINGS:
            return t(key)
    return t("err.generic")


def reset_session() -> None:
    """Forget the current bill (cached readings stay, so re-adding the same photo is instant)."""
    ss = st.session_state
    ss.pop("current_sha", None)
    ss["upload_gen"] = ss.get("upload_gen", 0) + 1


def render(err: BillDecoderError, *, on_retry: Callable[[], None], on_reset: Callable[[], None]) -> None:
    """Message, ONE action button, and a technical-details expander."""
    st.error(message_for(err), icon="🚫")
    if getattr(err, "retryable", False):
        st.button(t("btn.try_again"), key="err_action", on_click=on_retry, type="primary")
    else:
        st.button(t("err.another"), key="err_action", on_click=on_reset, type="primary")
    with st.expander(t("err.technical")):
        st.code(err.tech_detail or type(err).__name__, language=None)


def is_partial(result: BillResult) -> bool:
    return any(result.level1.get(k) is None for k in CORE_FIELDS)


def partial_banner(result: BillResult) -> None:
    if is_partial(result):
        st.info(t("err.partial"), icon="ℹ️")


def start_over_button() -> None:
    st.button(t("err.start_over"), key="start_over", on_click=reset_session, use_container_width=True)
