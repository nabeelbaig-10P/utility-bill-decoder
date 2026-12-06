"""Create Result Files page (for judges): run the batch for a folder of bills."""
from __future__ import annotations

import threading
import time
from pathlib import Path

import streamlit as st

from app import i18n_judges  # noqa: F401  (registers the copy)
from app.i18n import rtl, t

_ICON = {"wait": "⏳", "run": "🔄", "ok": "✓", "warn": "⚠", "fail": "✗"}


def _folder_error(kind: str, text: str) -> str | None:
    p = Path(text.strip()).expanduser()
    if kind == "output":
        return t("cr.err_output") if p.exists() and not p.is_dir() else None
    if not p.is_dir():
        return t("cr.err_missing")
    if kind == "templates" and not ((p / "level1.csv").is_file() and (p / "level2.csv").is_file()):
        return t("cr.err_templates")
    return None


def _inputs() -> tuple[dict[str, str], bool]:
    """Draw the three folder inputs; return the values and whether all are valid."""
    spec = [("bills", "cr.bills", "cr.tip_bills", "ph.folder_bills"),
            ("templates", "cr.templates", "cr.tip_templates", "ph.folder_templates"),
            ("output", "cr.output", "cr.tip_output", "ph.folder_output")]
    values: dict[str, str] = {}
    valid = True
    for kind, label, tip, ph in spec:
        values[kind] = st.text_input(t(label), value="", key=f"cr_{kind}", help=t(tip), placeholder=t(ph))
        values[kind] = values[kind].strip() or t(ph)
        err = _folder_error(kind, values[kind])
        if err:
            valid = False
            st.error(err)
    return values, valid


def _status_lines(state: dict[str, str]) -> str:
    return "\n\n".join(f"{_ICON[s]} {b}" for b, s in state.items())


def _run(values: dict[str, str], use_cache: bool):
    from billdecoder import pipeline

    events: dict[str, float] = {}
    lock = threading.Lock()
    box: dict[str, object] = {}

    def progress(step: str, message: str, fraction: float) -> None:
        if step.startswith("bill:"):
            with lock:
                events[step[5:]] = fraction

    def work() -> None:
        try:
            box["report"] = pipeline.run_batch(
                Path(values["bills"]).expanduser(), Path(values["templates"]).expanduser(),
                Path(values["output"]).expanduser(), use_cache=use_cache, progress=progress)
        except Exception as e:  # noqa: BLE001
            box["error"] = e

    th = threading.Thread(target=work, daemon=True)
    bar = st.progress(0.0, text=t("cr.running"))
    holder = st.empty()
    th.start()
    while th.is_alive():
        with lock:
            snap = dict(events)
        if snap:
            state = {b: ("ok" if f >= 1 else "run") for b, f in snap.items()}
            holder.markdown(_status_lines(state))
            bar.progress(sum(snap.values()) / len(snap), text=t("cr.running"))
        time.sleep(0.3)
    th.join()
    return box, bar, holder


def _show_results(report, values: dict[str, str]) -> None:
    from billdecoder import check_submission

    if report.failed:
        st.warning(t("cr.some_failed", n=len(report.failed), ids=", ".join(report.failed)))
    else:
        st.success(t("cr.saved_to", path=values["output"]))
    st.markdown(rtl(f"### {t('cr.summary')}"), unsafe_allow_html=True)
    rows = []
    for o in report.outcomes:
        icon = _ICON["fail"] if not o.ok else (_ICON["warn"] if o.uncertain or o.failed_checks else _ICON["ok"])
        rows.append({t("cr.col_bill"): o.bill_id, t("cr.col_result"): icon,
                     t("cr.col_seconds"): round(o.seconds, 1),
                     t("cr.col_uncertain"): len(o.uncertain), t("cr.col_notes"): o.error or ""})
    st.dataframe(rows, hide_index=True, use_container_width=True)
    st.markdown(rtl(f"### {t('cr.checks')}"), unsafe_allow_html=True)
    for line in check_submission.check(Path(values["templates"]).expanduser(), Path(values["output"]).expanduser()):
        st.markdown(f"{_ICON['ok'] if line.ok else _ICON['fail']} {line.message}")
    for path, key, name in ((report.level1_path, "cr.download1", "level1.csv"),
                            (report.level2_path, "cr.download2", "level2.csv")):
        p = Path(path)
        if p.is_file():
            st.download_button(t(key), data=p.read_bytes(), file_name=name, mime="text/csv", key=f"dl_{name}")


def render() -> None:
    st.markdown(rtl(f"## {t('results.title')}"), unsafe_allow_html=True)
    st.markdown(rtl(t("cr.intro")), unsafe_allow_html=True)
    values, valid = _inputs()
    use_cache = st.checkbox(t("cr.use_cache"), value=True, help=t("cr.tip_cache"), key="cr_cache")
    clicked = st.button(t("cr.run"), type="primary", disabled=not valid, key="cr_run")
    if clicked and valid:
        box, bar, holder = _run(values, use_cache)
        bar.empty()
        holder.empty()
        if "error" in box:
            st.error(t("cr.run_error"))
            with st.expander(t("err.technical")):
                st.code(f"{type(box['error']).__name__}: {box['error']}")
        else:
            st.session_state["cr_last"] = (box["report"], values)
    last = st.session_state.get("cr_last")
    if last:
        _show_results(*last)
    st.caption(t("cr.cli_label"))
    st.code(t("cr.cli"), language="bash")
