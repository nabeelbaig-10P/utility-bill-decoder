"""T6.4: friendly progress while the pipeline reads a bill."""
from __future__ import annotations

import streamlit as st

from app import i18n_bill  # noqa: F401
from app.i18n import t
from billdecoder import pipeline
from billdecoder.errors import BillDecoderError, ModelError
from billdecoder.schema import BillResult

STEP_KEYS = {
    "opening": "progress.opening",
    "reading": "progress.reading",
    "double_checking": "progress.checking",
    "rereading": "progress.closer",
    "finishing": "progress.done",
}


def step_text(step: str) -> str:
    return t(STEP_KEYS.get(step, "progress.reading"))


def read_with_progress(data: bytes, name: str, *, use_cache: bool = True) -> BillResult:
    """Read a one-page bill while showing a status box and progress bar. Raises BillDecoderError."""
    return read_pages_with_progress([(data, name)], use_cache=use_cache)


def read_pages_with_progress(pages: list[tuple[bytes, str]], *, use_cache: bool = True) -> BillResult:
    """Read a bill of one or more pages with a status box. One page uses read_bill. Raises BillDecoderError."""
    status = st.status(step_text("opening"), expanded=True)
    with status:
        bar = st.progress(0.0)

    def on_progress(step: str, _message: str, fraction: float) -> None:
        status.update(label=step_text(step), state="running")
        bar.progress(min(max(float(fraction), 0.0), 1.0))

    try:
        if len(pages) == 1:
            result = pipeline.read_bill(pages[0][0], pages[0][1], use_cache=use_cache, progress=on_progress)
        else:
            result = pipeline.read_bill_pages(pages, use_cache=use_cache, progress=on_progress)
    except BillDecoderError:
        status.update(state="error")
        raise
    except Exception as e:  # noqa: BLE001
        status.update(state="error")
        raise ModelError(f"{type(e).__name__}: {e}") from e
    bar.progress(1.0)
    status.update(label=t("progress.done"), state="complete", expanded=False)
    st.toast(t("toast.read_ok"), icon="✅")
    return result
