"""Multi-page upload (front + back) and the front-page-only hint (AppTest, patched pipeline)."""
from __future__ import annotations

import hashlib
import os
import sys
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1]
if str(SOURCE) not in sys.path:
    sys.path.insert(0, str(SOURCE))
os.environ.setdefault("LLM_BACKEND", "fake")

from streamlit.testing.v1 import AppTest  # noqa: E402

from app import i18n, i18n_pages  # noqa: E402,F401
from app.components import errors, upload  # noqa: E402
from tests.helpers_ui import make_result, png_bytes  # noqa: E402

FRONT_FIELDS = ("charges", "taxes", "total_charges", "total_taxes", "previous_reading", "current_reading")


def _front_only():
    r = make_result()
    for k in FRONT_FIELDS:
        r.level1[k] = [] if k in ("charges", "taxes") else None
    return r


def _app() -> AppTest:
    return AppTest.from_file(str(SOURCE / "app" / "streamlit_app.py"), default_timeout=60).run()


def _pages_state(at, pages, result=None):
    key = upload.page_key(pages)
    at.session_state["uploads"] = {key: pages[0]}
    at.session_state["page_sets"] = {key: pages}
    at.session_state["results"] = {key: result} if result is not None else {}
    at.session_state["errors"] = {}
    at.session_state["current_sha"] = key
    return key


class _F:
    def __init__(self, data, name):
        self._d, self.name = data, name

    def getvalue(self):
        return self._d


# ---------- pure helpers ----------
def test_page_key_single_page_is_image_sha():
    d = png_bytes()
    assert upload.page_key([(d, "a.png")]) == hashlib.sha256(d).hexdigest()


def test_page_key_is_ordered_and_unique():
    a, b = png_bytes((60, 40)), png_bytes((70, 40))
    k_ab = upload.page_key([(a, "a"), (b, "b")])
    assert k_ab != upload.page_key([(b, "b"), (a, "a")])
    assert k_ab != upload.page_key([(a, "a")])
    assert k_ab == upload.page_key([(a, "other"), (b, "names")])


def test_load_pages_keeps_order_and_handles_none():
    a, b = png_bytes((60, 40)), png_bytes((70, 40))
    assert upload.load_pages([_F(a, "front.png"), _F(b, "back.png")]) == [(a, "front.png"), (b, "back.png")]
    assert upload.load_pages(None) is None
    assert upload.load_pages([]) is None


def test_front_only_detection():
    assert errors.is_front_only(_front_only(), 1)
    assert not errors.is_front_only(_front_only(), 2)
    assert not errors.is_front_only(make_result(), 1)
    r = _front_only()
    r.level1["due_date"] = None
    r.level1["payable_within_due_date"] = None
    assert not errors.is_front_only(r, 1)
    r2 = _front_only()
    r2.level1["total_taxes"] = 5.0
    assert not errors.is_front_only(r2, 1)


# ---------- app behaviour ----------
def test_multi_page_reads_once_with_pages_in_order(monkeypatch):
    calls = []
    res = make_result()

    def fake_pages(pages, *, use_cache=True, progress=None):
        calls.append(list(pages))
        return res

    def no_single(*a, **k):
        raise AssertionError("read_bill must not be used for several pages")

    monkeypatch.setattr("billdecoder.pipeline.read_bill_pages", fake_pages, raising=False)
    monkeypatch.setattr("billdecoder.pipeline.read_bill", no_single)
    pages = [(png_bytes((60, 40)), "front.png"), (png_bytes((70, 40)), "back.png")]
    at = _app()
    _pages_state(at, pages)
    at.run()
    assert not at.exception
    assert len(calls) == 1 and calls[0] == pages
    at.run()
    at.session_state["lang"] = "ur"
    at.run()
    at.session_state["lang"] = "en"
    at.run()
    assert len(calls) == 1
    assert "Pay Rs 3,430" in " ".join(m.value for m in at.markdown)


def test_single_page_uses_read_bill(monkeypatch):
    calls = []
    res = make_result()

    def fake_one(data, name, *, use_cache=True, progress=None, **_):
        calls.append(name)
        return res

    def no_pages(*a, **k):
        raise AssertionError("read_bill_pages must not be used for one page")

    monkeypatch.setattr("billdecoder.pipeline.read_bill", fake_one)
    monkeypatch.setattr("billdecoder.pipeline.read_bill_pages", no_pages, raising=False)
    pages = [(png_bytes(), "only.png")]
    at = _app()
    _pages_state(at, pages)
    at.run()
    assert not at.exception
    assert calls == ["only.png"]
    at.run()
    assert calls == ["only.png"]


def test_front_hint_shown_for_one_page_front_only():
    at = _app()
    _pages_state(at, [(png_bytes(), "f.png")], _front_only())
    at.run()
    assert not at.exception
    hint = i18n.STRINGS["pages.front_only"]["en"]
    assert hint.startswith("This looks like only the front page of your bill.")
    assert any(hint == i.value for i in at.info)
    assert at.button(key="add_back_page").label == "Add the back page"


def test_front_hint_not_shown_for_full_bill_or_multi_page():
    at = _app()
    _pages_state(at, [(png_bytes(), "f.png")], make_result())
    at.run()
    assert not any("front page" in i.value for i in at.info)
    at2 = _app()
    _pages_state(at2, [(png_bytes((60, 40)), "f"), (png_bytes((70, 40)), "b")], _front_only())
    at2.run()
    assert not any("front page" in i.value for i in at2.info)


def test_front_hint_urdu():
    at = _app()
    _pages_state(at, [(png_bytes(), "f.png")], _front_only())
    at.run()
    at.session_state["lang"] = "ur"
    at.run()
    assert i18n.STRINGS["pages.front_only"]["ur"] in [i.value for i in at.info]
    assert at.button(key="add_back_page").label == i18n.STRINGS["pages.add_back"]["ur"]


def test_add_back_page_resets_upload():
    at = _app()
    _pages_state(at, [(png_bytes(), "f.png")], _front_only())
    at.run()
    at.button(key="add_back_page").click().run()
    assert not at.exception
    assert "current_sha" not in at.session_state
    assert i18n.STRINGS["hero.promise"]["en"] in " ".join(m.value for m in at.markdown)


def test_upload_screen_shows_two_sides_tip():
    at = _app()
    assert any(i18n.STRINGS["pages.tip"]["en"] in m.value for e in at.expander for m in e.markdown)
    assert i18n.STRINGS["pages.tip"]["en"].startswith("Many bills have two sides.")
    assert at.get("file_uploader")[0].proto.multiple_files


def test_thumbnails_numbered():
    at = _app()
    pages = [(png_bytes((60, 40)), "f"), (png_bytes((70, 40)), "b")]
    _pages_state(at, pages, make_result())
    at.run()
    assert at.button(key="thumb_open_1").label == "See page 1 larger"
    assert at.button(key="thumb_open_2").label == "See page 2 larger"
    assert i18n.STRINGS["pages.thumb_caption"]["en"].format(n=2) == "Page 2"
