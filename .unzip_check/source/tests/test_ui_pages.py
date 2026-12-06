"""T6.11/T6.12: Create Result Files page and Help page (AppTest, offline)."""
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

from app import i18n, i18n_judges  # noqa: E402,F401
from billdecoder.batch import BatchReport, BillOutcome  # noqa: E402




def _page(name: str, lang: str = "en") -> AppTest:
    script = (f"import sys\nsys.path.insert(0, {str(SOURCE)!r})\n"
              f"import streamlit as st\nst.session_state.setdefault('lang', {lang!r})\n"
              f"from app.pages import {name}\n{name}.render()\n")
    return AppTest.from_string(script, default_timeout=30)


def _mk_dirs(tmp_path: Path) -> dict[str, Path]:
    bills, tpl, out = tmp_path / "bills", tmp_path / "csv", tmp_path / "out"
    bills.mkdir(), tpl.mkdir()
    (tpl / "level1.csv").write_text("bill_id,json\nA_1,\n")
    (tpl / "level2.csv").write_text("bill_id,question_id,question,answer\nA_1,q1,Hi?,\n")
    return {"bills": bills, "templates": tpl, "output": out}


def test_bad_folders_show_errors_and_do_not_run(monkeypatch, tmp_path):
    called = []
    from billdecoder import pipeline
    monkeypatch.setattr(pipeline, "run_batch", lambda *a, **k: called.append(1))
    at = _page("create_results").run()
    at.text_input(key="cr_bills").set_value(str(tmp_path / "nope"))
    at.text_input(key="cr_templates").set_value(str(tmp_path / "nope2"))
    at.run()
    assert not at.exception
    assert len(at.error) >= 2
    assert at.button(key="cr_run").disabled
    assert not called


def test_controls_and_cli_box():
    at = _page("create_results").run()
    assert not at.exception
    assert at.checkbox(key="cr_cache").value is True
    assert at.button(key="cr_run").proto.type == "primary"
    assert at.text_input(key="cr_bills").placeholder == "../test/bills"
    assert any("python -m billdecoder.batch --bills ../test/bills --templates ../test/csv --out ../output"
               in c.value for c in at.code)


def test_run_produces_summary_and_downloads(monkeypatch, tmp_path):
    d = _mk_dirs(tmp_path)
    seen = {}

    def fake_run(bills, tpl, out, *, use_cache=True, progress=None):
        seen["args"] = (bills, tpl, out, use_cache)
        progress("bill:A_1", "Reading A_1", 0.0)
        out.mkdir(parents=True, exist_ok=True)
        (out / "level1.csv").write_text("bill_id,json\nA_1,{}\n")
        (out / "level2.csv").write_text("bill_id,question_id,question,answer\nA_1,q1,Hi?,Yes\n")
        progress("bill:A_1", "Done A_1", 1.0)
        return BatchReport([BillOutcome("A_1", True, 1.0)], out / "level1.csv", out / "level2.csv", out / "r.md")

    from billdecoder import pipeline
    monkeypatch.setattr(pipeline, "run_batch", fake_run)
    at = _page("create_results").run()
    at.text_input(key="cr_bills").set_value(str(d["bills"]))
    at.text_input(key="cr_templates").set_value(str(d["templates"]))
    at.text_input(key="cr_output").set_value(str(d["output"]))
    at.run()
    assert not at.error
    at.button(key="cr_run").click().run()
    assert not at.exception
    assert seen["args"] == (d["bills"], d["templates"], d["output"], True)
    assert len(at.dataframe) == 1
    assert (d["output"] / "level1.csv").is_file()
    # checker lines are shown as tick/cross lines
    assert any(m.value.startswith(("✓", "✗")) for m in at.markdown)
    # download buttons are rendered for both CSVs
    assert len(at.get("download_button")) == 2


def test_run_error_is_friendly(monkeypatch, tmp_path):
    d = _mk_dirs(tmp_path)
    from billdecoder import pipeline

    def boom(*a, **k):
        raise RuntimeError("kaput")

    monkeypatch.setattr(pipeline, "run_batch", boom)
    at = _page("create_results").run()
    for k in ("bills", "templates", "output"):
        at.text_input(key=f"cr_{k}").set_value(str(d[k]))
    at.run()
    at.button(key="cr_run").click().run()
    assert not at.exception
    assert any(e.value == i18n.STRINGS["cr.run_error"]["en"] for e in at.error)


@pytest.mark.parametrize("lang", ["en", "ur"])
def test_help_renders(lang):
    at = _page("help", lang).run()
    assert not at.exception
    assert len(at.expander) == 8
    assert at.expander[0].label == i18n.STRINGS["hp.q1"][lang]
    text = " ".join(m.value for m in at.markdown)
    assert i18n.STRINGS["hp.step2"][lang] in text
    assert i18n.STRINGS["hp.install_title"][lang] in text
    assert any("billdecoder.doctor" in c.value for c in at.code)


def test_new_strings_both_languages():
    for k, v in i18n.STRINGS.items():
        if k.startswith(("cr.", "hp.")):
            assert v["en"].strip() and v["ur"].strip(), k
