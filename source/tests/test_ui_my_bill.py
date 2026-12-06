"""T6.3-T6.10: upload, progress, hero, trust, errors and My Bill orchestration (AppTest, fake backend)."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[1]
if str(SOURCE) not in sys.path:
    sys.path.insert(0, str(SOURCE))
os.environ.setdefault("LLM_BACKEND", "fake")

from streamlit.testing.v1 import AppTest  # noqa: E402

from app import i18n, i18n_bill  # noqa: E402,F401
from app.components import hero, trust  # noqa: E402
from billdecoder import errors as be  # noqa: E402
from tests.helpers_ui import inject, make_result  # noqa: E402


def _app() -> AppTest:
    return AppTest.from_file(str(SOURCE / "app" / "streamlit_app.py"), default_timeout=60).run()


def _md(at) -> str:
    return " ".join(m.value for m in at.markdown)


def _shown(at, result, **kw) -> AppTest:
    inject(at, result, **kw)
    at.run()
    assert not at.exception
    return at


# ---------- upload screen ----------
def test_upload_screen_has_promise_samples_and_hidden_camera():
    at = _app()
    assert i18n.STRINGS["hero.promise"]["en"] in _md(at)
    assert len([b for b in at.button if b.key and b.key.startswith("sample_")]) >= 2
    assert not at.get("camera_input")
    assert i18n.STRINGS["upload.privacy"]["en"] in " ".join(c.value for c in at.caption)
    assert any(e.label == i18n.STRINGS["tips.title"]["en"] for e in at.expander)


def test_sample_button_reads_once_and_shows_hero(monkeypatch):
    calls = []
    res = make_result()

    def fake_read(data, name, *, use_cache=True, progress=None, **_):
        calls.append(name)
        for step in ("opening", "reading", "double_checking", "finishing"):
            progress and progress(step, step, 0.5)
        return res

    monkeypatch.setattr("billdecoder.pipeline.read_bill", fake_read)
    at = _app()
    at.button(key="sample_1").click().run()
    assert not at.exception
    assert "Pay Rs 3,430 by 21 Apr 2026" in _md(at)
    assert len(calls) == 1
    at.run()
    at.session_state["lang"] = "ur"
    at.run()
    at.session_state["lang"] = "en"
    at.run()
    assert len(calls) == 1
    assert "Pay Rs 3,430" in _md(at)


# ---------- hero ----------
def test_hero_numbers_and_tiles():
    at = _shown(_app(), make_result())
    md = _md(at)
    assert "Pay Rs 3,430 by 21 Apr 2026" in md
    assert "After the due date: Rs 3,716 (Rs 286 more)" in md
    tiles = {m.label: m for m in at.metric}
    assert tiles["Units used"].value == "151 units"
    assert tiles["Taxes"].value == "Rs 569.62"
    assert tiles["This month's bill"].value
    assert all(m.help for m in at.metric)
    assert "You used 151 units this month." in md
    assert "Taxes are about" in md


def test_due_chip_future_today_past():
    from datetime import date
    today = date(2026, 4, 16)
    assert hero.due_chip("2026-04-21", today) == "5 days left"
    assert hero.due_chip("2026-04-17", today) == "1 day left"
    assert hero.due_chip("2026-04-16", today) == "Due today"
    assert hero.due_chip("2026-04-01", today) == "Due date was 1 Apr 2026"
    assert hero.due_chip(None, today) is None


def test_null_values_show_not_shown():
    r = make_result(null_fields=("arrears", "total_taxes", "payable_after_due_date", "payable_within_due_date"))
    at = _shown(_app(), r)
    tiles = {m.label: m.value for m in at.metric}
    assert tiles["Taxes"] == "Not shown on bill"
    assert tiles["Earlier unpaid amount"] == "Not shown on bill"
    assert "Amount to pay: Not shown on bill" in _md(at)


def test_urdu_changes_hero_title():
    at = _shown(_app(), make_result())
    at.session_state["lang"] = "ur"
    at.run()
    assert not at.exception
    assert "ادا کریں" in _md(at)
    assert "Pay Rs" not in _md(at)


def test_credit_arrears_labelled():
    r = make_result()
    r.level1["arrears"] = -120.0
    at = _shown(_app(), r)
    assert "credit" in {m.label: m.value for m in at.metric}["Earlier unpaid amount"]


# ---------- trust ----------
def test_trust_banner_all_checked():
    at = _shown(_app(), make_result())
    assert any("We read your bill twice" in s.value and "matched" in s.value for s in at.success)
    assert not at.warning
    assert any(e.label == "Checks we ran" for e in at.expander)


def test_uncertain_field_shows_warning_and_badge():
    r = make_result(overrides={"arrears": "uncertain", "total_taxes": "uncertain"})
    at = _shown(_app(), r)
    assert any("2 details need a quick look" in w.value for w in at.warning)
    assert trust.badge("uncertain") == "⚠ Please check"
    assert trust.badge("agreed") == "✓ Checked"
    assert trust.badge("missing") == "— Not shown on bill"
    assert trust.badge("math_resolved") == trust.badge("reread_resolved") == "✓ Checked"
    assert "Our two readers saw different numbers" in trust.badge_help("uncertain")


def test_checks_listed_in_plain_words():
    at = _shown(_app(), make_result())
    text = " ".join(m.value for e in at.expander if e.label == "Checks we ran" for m in e.markdown)
    assert "Charges add up to the total" in text
    assert "payable_within" not in text


def test_partial_banner_only_when_core_missing():
    at = _shown(_app(), make_result())
    assert not at.info
    at2 = _shown(_app(), make_result(null_fields=("due_date",)))
    assert any("We read most of your bill" in i.value for i in at2.info)


# ---------- errors ----------
@pytest.mark.parametrize("exc,action", [
    (be.ImageUnreadable("bad bytes"), "Try another photo"),
    (be.ImageTooSmall("10x10"), "Try another photo"),
    (be.NotAnElectricityBill("classifier said no"), "Try another photo"),
    (be.MissingApiKey("GOOGLE_API_KEY is not set"), "Try another photo"),
    (be.ModelError("503 upstream"), "Try again"),
    (be.RateLimited("429"), "Try again"),
])
def test_error_paths(exc, action):
    at = _shown(_app(), None, error=exc)
    assert [e.value for e in at.error] == [exc.user_message]
    assert at.button(key="err_action").label == action
    assert any(e.label == "Technical details" for e in at.expander)
    assert exc.tech_detail in " ".join(c.value for e in at.expander for c in e.code)
    assert not at.metric


def test_corrupt_file_through_real_pipeline():
    at = _app()
    inject(at, None, data=b"this is not an image", name="x.png")
    at.run()
    assert not at.exception
    assert [e.value for e in at.error] == [be.ImageUnreadable().user_message]


def test_tiny_image_through_real_pipeline():
    from tests.helpers_ui import png_bytes
    at = _app()
    inject(at, None, data=png_bytes((20, 20)), name="x.png")
    at.run()
    assert not at.exception
    assert [e.value for e in at.error] == [be.ImageTooSmall().user_message]


def test_error_via_sample_then_retry_succeeds(monkeypatch):
    state = {"n": 0}
    res = make_result()

    def flaky(data, name, *, use_cache=True, progress=None, **_):
        state["n"] += 1
        if state["n"] == 1:
            raise be.ModelError("boom")
        return res

    monkeypatch.setattr("billdecoder.pipeline.read_bill", flaky)
    at = _app()
    at.button(key="sample_1").click().run()
    assert at.error and not at.metric
    at.button(key="err_action").click().run()
    assert not at.error
    assert "Pay Rs 3,430" in _md(at)
    assert state["n"] == 2


def test_error_message_in_urdu():
    at = _shown(_app(), None, error=be.ModelError("x"))
    at.session_state["lang"] = "ur"
    at.run()
    assert at.error[0].value == i18n.STRINGS["err.ModelError"]["ur"]


def test_start_over_clears_current_bill():
    at = _shown(_app(), make_result())
    at.button(key="start_over").click().run()
    assert not at.exception
    assert "current_sha" not in at.session_state
    assert not at.metric
    assert i18n.STRINGS["hero.promise"]["en"] in _md(at)
