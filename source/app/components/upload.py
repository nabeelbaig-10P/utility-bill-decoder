"""T6.3: upload card, camera toggle, sample buttons, tips, thumbnail."""
from __future__ import annotations

import hashlib
from collections.abc import Iterable
from pathlib import Path

import streamlit as st

from app import i18n_bill, i18n_pages  # noqa: F401  (registers the copy)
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


def page_key(pages: list[tuple[bytes, str]]) -> str:
    """Stable id for a set of pages. One page: the sha256 of that image. Several: sha256 of the ordered page hashes."""
    hashes = [hashlib.sha256(data).hexdigest() for data, _ in pages]
    if len(hashes) == 1:
        return hashes[0]
    return hashlib.sha256("|".join(hashes).encode()).hexdigest()


def load_pages(files: Iterable | None) -> list[tuple[bytes, str]] | None:
    """Turn uploaded file objects into (bytes, filename) pages, keeping the order chosen. None when empty."""
    pages = [(f.getvalue(), f.name) for f in (files or [])]
    return pages or None


def render() -> list[tuple[bytes, str]] | None:
    """Draw the upload screen. Returns one (bytes, filename) per page, in order, or None."""
    st.markdown(rtl(f"<h1>{t('hero.promise')}</h1>"), unsafe_allow_html=True)
    st.caption(t("hero.providers"))
    picked: list[tuple[bytes, str]] | None = None
    with st.container(border=True):
        st.subheader(t("upload.card_title"))
        ups = st.file_uploader(t("pages.label"), type=ACCEPTED, help=t("pages.help"),
                               accept_multiple_files=True, key=f"uploader_{_gen()}")
        picked = load_pages(ups)
        if st.toggle(t("upload.camera_toggle"), key=f"camera_on_{_gen()}"):
            shot = st.camera_input(t("upload.camera_label"), key=f"camera_{_gen()}")
            if shot is not None and picked is None:
                picked = [(shot.getvalue(), shot.name or "camera.jpg")]
    st.markdown(rtl(f"**{t('upload.sample_heading')}**"), unsafe_allow_html=True)
    samples = sample_files()
    cols = st.columns(max(len(samples), 1))
    for i, (col, path) in enumerate(zip(cols, samples), start=1):
        if col.button(t("upload.sample_button", provider=_provider_label(path)), key=f"sample_{i}", use_container_width=True):
            picked = [(path.read_bytes(), path.name)]
    with st.expander(t("tips.title")):
        st.markdown(rtl(t("pages.tip")), unsafe_allow_html=True)
        for k in ("tips.flat", "tips.light", "tips.corners"):
            st.markdown(rtl(t(k)), unsafe_allow_html=True)
    st.caption(t("upload.privacy"))
    return picked


def _enlarged(data: bytes) -> None:
    st.image(data, use_container_width=True)
    if st.button(t("up.close"), key="thumb_close"):
        st.rerun()


def thumbnail(data: bytes, index: int = 1, total: int = 1) -> None:
    """Small preview; the button opens a larger view in a dialog. Silently skipped if it cannot be drawn."""
    caption = t("upload.thumb_caption") if total == 1 else t("pages.thumb_caption", n=index)
    try:
        st.image(data, width=140, caption=caption)
    except Exception:  # noqa: BLE001  (e.g. HEIC cannot be previewed in a browser)
        return
    label = t("upload.thumb_open") if total == 1 else t("pages.thumb_open", n=index)
    key = "thumb_open" if total == 1 else f"thumb_open_{index}"
    if st.button(label, key=key):
        st.dialog(t("up.dialog_title"), width="large")(_enlarged)(data)


def thumbnails(pages: list[tuple[bytes, str]]) -> None:
    for i, (data, _name) in enumerate(pages, start=1):
        thumbnail(data, i, len(pages))
