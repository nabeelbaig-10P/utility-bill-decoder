"""T6.3: upload card, camera toggle, sample buttons, tips, thumbnail."""
from __future__ import annotations

from pathlib import Path

import streamlit as st

from app import i18n_bill  # noqa: F401  (registers the copy)
from app.i18n import rtl, t

ACCEPTED = ["png", "jpg", "jpeg", "webp", "heic"]
SAMPLE_DIR = Path(__file__).resolve().parents[2] / "samples"  # sample bills shipped inside source/
SAMPLE_PREFIXES = ("KESC", "LESCO", "IESCO")  # one sample per provider


def _provider_label(path: Path) -> str:
    return {"KESC": "K-Electric", "LESCO": "LESCO", "IESCO": "IESCO"}.get(path.stem.split("_")[0], "")


def sample_files() -> list[Path]:
    """Up to three train bills (one per provider) offered as samples."""
    found = []
    for prefix in SAMPLE_PREFIXES:
        candidates = sorted(SAMPLE_DIR.glob(f"{prefix}_*.*"))
        if candidates:
            found.append(candidates[-1])  # general rule: the highest-numbered train bill of each provider
    return found


def _gen() -> int:
    return st.session_state.get("upload_gen", 0)


def render() -> tuple[bytes, str] | None:
    """Draw the upload screen. Returns (bytes, filename) when the person picks a bill, else None."""
    st.markdown(rtl(f"<h1>{t('hero.promise')}</h1>"), unsafe_allow_html=True)
    st.caption(t("hero.providers"))
    picked: tuple[bytes, str] | None = None
    with st.container(border=True):
        st.subheader(t("upload.card_title"))
        up = st.file_uploader(t("upload.label"), type=ACCEPTED, help=t("upload.help"),
                              key=f"uploader_{_gen()}")
        if up is not None:
            picked = (up.getvalue(), up.name)
        if st.toggle(t("upload.camera_toggle"), key=f"camera_on_{_gen()}"):
            shot = st.camera_input(t("upload.camera_label"), key=f"camera_{_gen()}")
            if shot is not None and picked is None:
                picked = (shot.getvalue(), shot.name or "camera.jpg")
    st.markdown(rtl(f"**{t('upload.sample_heading')}**"), unsafe_allow_html=True)
    samples = sample_files()
    cols = st.columns(max(len(samples), 1))
    for i, (col, path) in enumerate(zip(cols, samples), start=1):
        if col.button(t("upload.sample_button", provider=_provider_label(path)), key=f"sample_{i}", use_container_width=True):
            picked = (path.read_bytes(), path.name)
    with st.expander(t("tips.title")):
        for k in ("tips.flat", "tips.light", "tips.corners"):
            st.markdown(rtl(t(k)), unsafe_allow_html=True)
    st.caption(t("upload.privacy"))
    return picked


def _enlarged(data: bytes) -> None:
    st.image(data, use_container_width=True)
    if st.button(t("up.close"), key="thumb_close"):
        st.rerun()


def thumbnail(data: bytes) -> None:
    """Small preview; the button opens a larger view in a dialog. Silently skipped if it cannot be drawn."""
    try:
        st.image(data, width=140, caption=t("upload.thumb_caption"))
    except Exception:  # noqa: BLE001  (e.g. HEIC cannot be previewed in a browser)
        return
    if st.button(t("upload.thumb_open"), key="thumb_open"):
        st.dialog(t("up.dialog_title"), width="large")(_enlarged)(data)
