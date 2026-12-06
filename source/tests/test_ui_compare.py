"""T7.1: Compare Bills page (AppTest, injected BillResult fixtures, no LLM)."""
from __future__ import annotations

import os
import sys
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1]
if str(SOURCE) not in sys.path:
    sys.path.insert(0, str(SOURCE))
os.environ.setdefault("LLM_BACKEND", "fake")

from streamlit.testing.v1 import AppTest  # noqa: E402

from app import i18n, i18n_compare  # noqa: E402,F401
from billdecoder import errors as be  # noqa: E402
from tests.helpers_ui import make_result, png_bytes  # noqa: E402

SHA_A, SHA_B = "a" * 64, "b" * 64


def _page(lang: str = "en") -> AppTest:
    script = (f"import sys\nsys.path.insert(0, {str(SOURCE)!r})\n"
              f"import streamlit as st\nst.session_state.setdefault('lang', {lang!r})\n"
              "from app.pages import compare\ncompare.render()\n")
    return AppTest.from_string(script, default_timeout=30)


def _res(sha, **l1):
    r = make_result(sha=sha)
    r.level1.update(l1)
    return r


def _inject(at, a=None, b=None, errs=None):
    at.session_state["uploads"] = {SHA_A: (png_bytes(), "a.png"), SHA_B: (png_bytes(), "b.png")}
    at.session_state["results"] = {s: r for s, r in ((SHA_A, a), (SHA_B, b)) if r is not None}
    at.session_state["errors"] = errs or {}
    at.session_state["cmp_sha"] = {"a": SHA_A, "b": SHA_B}


def _text(at) -> str:
    parts = [m.value for m in at.markdown] + [m.value for m in at.metric] + [m.delta for m in at.metric]
    parts += [c.value for c in at.caption]
    return " ".join(str(p) for p in parts)


def _l1(**kw):
    base = dict(payable_within_due_date=1000.0, units_consumed=100, total_taxes=100.0, current_bill=900.0)
    base.update(kw)
    return base


def test_pure_cost_per_unit_is_current_bill_over_units():
    from app.pages import compare
    assert compare.cost_per_unit({"current_bill": 900.0, "units_consumed": 100}) == 9.0
    assert compare.cost_per_unit({"current_bill": None, "units_consumed": 100}) is None
    assert compare.cost_per_unit({"current_bill": 900.0, "units_consumed": 0}) is None


def test_empty_page_shows_two_slots_with_samples_and_uploaders():
    at = _page().run()
    assert not at.exception
    assert len(at.selectbox) == 2
    assert at.selectbox[0].placeholder
    assert i18n.STRINGS["cmp.bill_a"]["en"] in _text(at)
    assert i18n.STRINGS["cmp.bill_b"]["en"] in _text(at)


def test_differences_arrows_and_words():
    at = _page()
    _inject(at, _res(SHA_A, **_l1()), _res(SHA_B, **_l1(payable_within_due_date=1412.0, units_consumed=88,
                                                         current_bill=1000.0, total_taxes=100.0)))
    at.run()
    assert not at.exception
    txt = _text(at)
    assert "↑ Rs 412 more than Bill A" in txt
    assert "↓ 12 units fewer than Bill A" in txt
    assert "Rs 1,412" in txt
    assert "estimate" in txt.lower()
    # cost per unit B = 1000/88 = 11.36
    assert "Rs 11.36" in txt
    assert "Rs 9" in txt


def test_summary_sentence_is_computed():
    at = _page()
    _inject(at, _res(SHA_A, **_l1()), _res(SHA_B, **_l1(payable_within_due_date=1412.0, units_consumed=88)))
    at.run()
    assert "Bill B is Rs 412 more than Bill A to pay by the due date and uses 12 units fewer." in _text(at)


def test_same_values_say_same():
    at = _page()
    _inject(at, _res(SHA_A, **_l1()), _res(SHA_B, **_l1()))
    at.run()
    assert "= Same as Bill A" in _text(at)


def test_null_values_show_not_shown_and_no_arrow():
    at = _page()
    _inject(at, _res(SHA_A, **_l1()), _res(SHA_B, **_l1(total_taxes=None, units_consumed=None)))
    at.run()
    assert not at.exception
    txt = _text(at)
    assert i18n.STRINGS["not_shown"]["en"] in txt
    assert i18n.STRINGS["cmp.cannot_compare"]["en"] in txt


def test_error_in_a_slot_uses_error_component():
    at = _page()
    _inject(at, None, _res(SHA_B, **_l1()), errs={SHA_A: be.ModelError("boom")})
    at.run()
    assert not at.exception
    assert len(at.error) == 1
    assert at.button(key="err_action")


def test_urdu_title_and_labels():
    at = _page("ur")
    _inject(at, _res(SHA_A, **_l1()), _res(SHA_B, **_l1(payable_within_due_date=1412.0)))
    at.run()
    assert not at.exception
    assert i18n.STRINGS["cmp.title"]["ur"] in _text(at)
    assert i18n.STRINGS["cmp.bill_a"]["ur"] in _text(at)


def test_page_appears_in_navigation_after_my_bill():
    script = (f"import runpy, streamlit as st\n"
              "orig = st.navigation\n"
              "def nav(pages, **k):\n"
              "    st.session_state['_nav'] = [(p.title, p.url_path) for v in pages.values() for p in v]\n"
              "    return orig(pages, **k)\n"
              "st.navigation = nav\n"
              f"runpy.run_path({str(SOURCE / 'app' / 'streamlit_app.py')!r})\n")
    at = AppTest.from_string(script, default_timeout=60).run()
    nav = at.session_state["_nav"]
    paths = [p for _, p in nav]
    assert "compare" in paths
    titles = [n for n, _ in nav]
    assert paths.index("compare") == titles.index(i18n.STRINGS["nav.my_bill"]["en"]) + 1
    assert nav[paths.index("compare")][0] == i18n.STRINGS["nav.compare"]["en"]
