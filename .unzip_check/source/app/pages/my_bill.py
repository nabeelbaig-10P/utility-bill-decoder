"""Page: My Bill. upload -> progress -> hero -> trust -> details -> history -> ask."""
from __future__ import annotations

import hashlib
import importlib

import streamlit as st

from app import i18n_bill  # noqa: F401
from app.components import errors, hero, progress, trust, upload
from billdecoder.errors import BillDecoderError

_LATE_COMPONENTS = ("details", "history", "ask")


def _store() -> tuple[dict, dict, dict]:
    ss = st.session_state
    return ss.setdefault("uploads", {}), ss.setdefault("results", {}), ss.setdefault("errors", {})


def _retry(sha: str) -> None:
    st.session_state.setdefault("errors", {}).pop(sha, None)


def _render_late(result) -> None:
    for name in _LATE_COMPONENTS:
        try:
            mod = importlib.import_module(f"app.components.{name}")
        except ImportError:
            continue
        mod.render(result)


def render() -> None:
    uploads, results, errs = _store()
    slot = st.empty()
    sha = st.session_state.get("current_sha")
    if sha is None:
        with slot.container():
            picked = upload.render()
        if picked is None:
            return
        data, name = picked
        sha = hashlib.sha256(data).hexdigest()
        uploads[sha] = (data, name)
        errs.pop(sha, None)
        st.session_state["current_sha"] = sha
    slot.empty()
    if sha not in uploads:
        errors.reset_session()
        st.rerun()
    data, name = uploads[sha]
    upload.thumbnail(data)

    if sha not in results and sha not in errs:
        try:
            results[sha] = progress.read_with_progress(data, name)
        except BillDecoderError as e:
            errs[sha] = e
    if sha in errs:
        errors.render(errs[sha], on_retry=lambda: _retry(sha), on_reset=errors.reset_session)
        return

    result = results[sha]
    hero.render(result)
    errors.partial_banner(result)
    trust.render(result)
    _render_late(result)
    errors.start_over_button()
