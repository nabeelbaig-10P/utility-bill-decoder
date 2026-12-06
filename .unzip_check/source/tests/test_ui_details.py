"""T6.6/T6.8/T6.9: details, history and ask components (AppTest, fake backend, no LLM)."""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[1]
if str(SOURCE) not in sys.path:
    sys.path.insert(0, str(SOURCE))
os.environ.setdefault("LLM_BACKEND", "fake")

from streamlit.testing.v1 import AppTest  # noqa: E402

from app import glossary, i18n  # noqa: E402
from billdecoder import level1  # noqa: E402
from billdecoder.errors import ModelError  # noqa: E402
from billdecoder.qa import router  # noqa: E402
from billdecoder.schema import Answer, BillResult, LineItem  # noqa: E402
from tests.helpers_qa import bill_from_golden, golden_paths, make_bill, pr  # noqa: E402
from tests.test_qa_router import SETTINGS, TEMPLATE_Q, StubClient  # noqa: E402

STEMS = [p.stem for p in golden_paths()]


def make_result(bill, status: dict | None = None, sha: str = "sha1") -> BillResult:
    return BillResult(extended=bill, level1=level1.project(bill), field_status=status or {}, validation=[],
                      warnings=[], models_used=[], timings={}, cache_hits=0, image_sha=sha)


def golden_result(stem: str, **kw) -> BillResult:
    return make_result(bill_from_golden(next(p for p in golden_paths() if p.stem == stem)), **kw)


# ---------- scripts run inside AppTest ----------
def _details_script(result, lang="en"):
    import streamlit as st
    st.session_state["lang"] = lang
    from app.components import details
    details.render(result)


def _history_script(result, lang="en"):
    import streamlit as st
    st.session_state["lang"] = lang
    from app.components import history
    history.render(result)


def _ask_script(result, lang="en"):
    import streamlit as st
    st.session_state["lang"] = lang
    from app.components import ask
    ask.render(result)


def run(script, result, lang="en") -> AppTest:
    at = AppTest.from_function(script, args=(result, lang), default_timeout=30).run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def charts(at):
    return at.get("vega_lite_chart") + at.get("arrow_vega_lite_chart")


def page_text(at: AppTest) -> str:
    parts = [m.value for m in at.markdown] + [c.value for c in at.caption] + [s.value for s in at.subheader] + [w.value for w in at.warning] + [w.value for w in at.info]
    parts += [b.label for b in at.button] + [e.label for e in at.expander]
    return "\n".join(str(p) for p in parts)


# ---------- details ----------
FIELD_KEYS = ["provider", "tariff", "sanctioned_load_kw", "bill_month", "reading_date", "issue_date", "due_date",
              "previous_reading", "current_reading", "units_consumed", "charges", "total_charges", "taxes",
              "total_taxes", "current_bill", "arrears", "payable_within_due_date", "payable_after_due_date"]


@pytest.mark.parametrize("stem", STEMS)
@pytest.mark.parametrize("lang", ["en", "ur"])
def test_every_level1_field_appears(stem, lang):
    res = golden_result(stem)
    at = run(_details_script, res, lang)
    text = page_text(at)
    for k in FIELD_KEYS:
        assert i18n.STRINGS[f"field.{k}"][lang] in text, k


@pytest.mark.parametrize("stem", STEMS)
def test_every_line_item_has_explanation_and_amount(stem):
    res = golden_result(stem)
    at = run(_details_script, res)
    text = page_text(at)
    for item in list(res.extended.charges) + list(res.extended.taxes):
        if item.amount.value is None:
            continue
        kind = "tax" if item.type in glossary_tax() else "charge"
        assert glossary.explain(kind, item.type, "en") in text
        amt = abs(item.amount.value)
        assert (f"{amt:,.2f}".rstrip("0").rstrip(".") in text) or f"{amt:,.0f}" in text


def glossary_tax():
    return {"gst", "electricity_duty", "income_tax", "municipal_tax", "other_tax"}


def test_credit_is_green_minus_with_word():
    bill = make_bill(units_consumed=100, current_bill=900, total_charges=1000, total_taxes=0, charges=[
        LineItem(label_as_printed="Subsidy", type="subsidy", amount=pr(-100.0)),
        LineItem(label_as_printed="Energy Charge", type="energy", amount=pr(1100.0)),
    ])
    at = run(_details_script, make_result(bill))
    text = page_text(at)
    assert ":green[" in text and "-Rs 100" in text and "credit" in text
    assert "Rs 1,100" in text and "Subsidy" in text


def test_readings_card_ok_and_mismatch():
    ok = make_bill(previous_reading=100, current_reading=251, units_consumed=151, current_bill=10)
    text = page_text(run(_details_script, make_result(ok)))
    assert "100" in text and "251" in text and "151 units" in text and "✓ This matches" in text
    bad = make_bill(previous_reading=100, current_reading=251, units_consumed=300, current_bill=10)
    text = page_text(run(_details_script, make_result(bad)))
    assert "meter multiplier" in text and "✓ This matches" not in text


def test_chart_and_degrade():
    at = run(_details_script, golden_result("KESC_0008"))
    assert charts(at)
    empty = run(_details_script, make_result(make_bill()))
    assert not charts(empty)
    assert i18n.STRINGS["not_shown"]["en"] in page_text(empty)


def test_status_badges():
    res = golden_result("KESC_0008", status={"units_consumed": "uncertain", "current_bill": "agreed",
                                             "arrears": "missing"})
    text = page_text(run(_details_script, res))
    assert "Please check" in text and "Checked" in text and "Not shown on bill" in text


def test_download_and_technical_view():
    res = golden_result("KESC_0008")
    at = run(_details_script, res)
    assert [e.label for e in at.expander if e.label == "Show all details"]
    assert [e.label for e in at.expander if e.label == "Technical view"]
    assert at.json


# ---------- history ----------
@pytest.mark.parametrize("stem", STEMS)
def test_history_chart_renders(stem):
    res = golden_result(stem)
    at = run(_history_script, res)
    assert charts(at)
    assert "highest month" in page_text(at) and "average" in page_text(at)


def test_history_without_rows():
    at = run(_history_script, make_result(make_bill()))
    assert not charts(at)
    assert i18n.STRINGS["history.none"]["en"] in page_text(at)


# ---------- ask ----------
PILLS = ["How much tax am I paying?", "What if I pay late?", "How many units did I use?",
         "Is this bill higher than last month?", "What is FPA?", "What's my average monthly use?"]


@pytest.fixture
def stub(monkeypatch):
    from billdecoder import pipeline
    calls: list[str] = []

    def fake(result, question, *, use_cache=True):
        calls.append(question)
        return Answer(text=f"ANSWER to {question}", answer_kind="estimate", steps=["step one", "step two"],
                      fields_used=[], intent="x", source="registry")
    monkeypatch.setattr(pipeline, "answer_question", fake)
    return calls


def test_six_pills_exact():
    at = run(_ask_script, golden_result("KESC_0008"))
    labels = [b.label for b in at.button]
    for q in PILLS:
        assert q in labels
    assert len([b for b in at.button if b.label in PILLS]) == 6


@pytest.mark.parametrize("q", PILLS)
def test_pill_tap_asks_immediately(stub, q):
    at = run(_ask_script, golden_result("KESC_0008"))
    next(b for b in at.button if b.label == q).click().run()
    assert not at.exception
    assert stub == [q]
    text = page_text(at)
    assert f"ANSWER to {q}" in text
    assert "Estimate" in text and "How we worked this out" in text and "Based only on this bill." in text
    assert "step one" in text


def test_free_text_and_history_kept(stub):
    res = golden_result("KESC_0008")
    at = run(_ask_script, res)
    assert at.chat_input[0].placeholder == i18n.STRINGS["ph.question"]["en"]
    at.chat_input[0].set_value("Why so high?").run()
    assert stub == ["Why so high?"]
    assert len(at.chat_message) == 2
    at.run()
    assert stub == ["Why so high?"]  # a rerun does not ask again
    assert len(at.chat_message) == 2
    assert "chat_sha1" in at.session_state


def test_history_is_per_bill(stub):
    a = run(_ask_script, golden_result("KESC_0008", sha="aaa"))
    a.chat_input[0].set_value("one").run()
    b = AppTest.from_function(_ask_script, args=(golden_result("KESC_0008", sha="bbb"), "en")).run()
    assert len(b.chat_message) == 0


def test_error_in_bubble_with_try_again(monkeypatch):
    from billdecoder import pipeline
    state = {"n": 0}

    def flaky(result, question, *, use_cache=True):
        state["n"] += 1
        if state["n"] == 1:
            raise ModelError("boom")
        return Answer(text="OK now", answer_kind="exact", steps=[], fields_used=[], intent="x", source="router")
    monkeypatch.setattr(pipeline, "answer_question", flaky)
    at = run(_ask_script, golden_result("KESC_0008"))
    at.chat_input[0].set_value("hello there").run()
    assert not at.exception
    assert at.error and "reading service" in at.error[0].value
    retry = next(b for b in at.button if b.label == "Try again")
    retry.click().run()
    assert "OK now" in page_text(at) and not at.error
    assert "Estimate" not in page_text(at)


def test_urdu_note_and_labels(stub):
    at = run(_ask_script, golden_result("KESC_0008"), "ur")
    assert i18n.STRINGS["ur_note"]["ur"] in page_text(at)
    assert i18n.STRINGS["ask.q_tax"]["ur"] in [b.label for b in at.button]


@pytest.mark.parametrize("stem", STEMS[:2])
def test_template_questions_match_router(monkeypatch, stem):
    from billdecoder import pipeline
    res = golden_result(stem)
    client, expected = StubClient(), {}
    for q, _ in TEMPLATE_Q:
        expected[q] = router.answer(res, q, client=client, settings=SETTINGS).text
    monkeypatch.setattr(pipeline, "answer_question",
                        lambda r, q, *, use_cache=True: router.answer(r, q, client=client, settings=SETTINGS))
    at = run(_ask_script, res)
    for q, _ in TEMPLATE_Q:
        at.chat_input[0].set_value(q).run()
        assert not at.exception
    texts = [m.value for m in at.markdown]
    for q, _ in TEMPLATE_Q:
        assert expected[q] in texts, q
    assert re.search(r"Based only", page_text(at))
