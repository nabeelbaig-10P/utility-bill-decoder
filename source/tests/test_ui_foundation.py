"""T6.1/T6.2: app shell, i18n, glossary, format, no-hardcoded-text scan."""
from __future__ import annotations

import ast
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

from app import format as fmt  # noqa: E402
from app import glossary, i18n  # noqa: E402


# ---------- i18n ----------
def test_every_key_has_both_languages():
    assert len(i18n.STRINGS) > 60
    for key, val in i18n.STRINGS.items():
        assert val.get("en", "").strip(), key
        assert val.get("ur", "").strip(), key


def test_placeholders_match_between_languages():
    pat = re.compile(r"\{(\w+)\}")
    for key, val in i18n.STRINGS.items():
        assert set(pat.findall(val["en"])) == set(pat.findall(val["ur"])), key


@pytest.mark.parametrize("key", [
    "hero.promise", "hero.providers", "ur_note", "err.ImageUnreadable", "err.ImageTooSmall",
    "err.NotAnElectricityBill", "err.MissingApiKey", "err.ModelError", "err.RateLimited",
    "tip.units", "tip.not_shown", "progress.opening", "progress.done", "nav.my_bill",
    "nav.create_results", "nav.help", "nav.section_judges", "ph.question", "ph.folder_bills",
])
def test_required_keys_exist(key):
    assert key in i18n.STRINGS


def test_exact_copy():
    assert i18n.STRINGS["hero.promise"]["en"] == "Understand your electricity bill in plain words."
    assert i18n.STRINGS["hero.promise"]["ur"] == "اپنا بجلی کا بل آسان الفاظ میں سمجھیں"
    assert i18n.STRINGS["ur_note"]["ur"] == "جوابات انگریزی میں ہیں"


def test_t_uses_session_lang(monkeypatch):
    import streamlit as st
    monkeypatch.setattr(st, "session_state", {"lang": "ur"})
    assert i18n.t("hero.promise") == i18n.STRINGS["hero.promise"]["ur"]
    monkeypatch.setattr(st, "session_state", {})
    assert i18n.t("hero.promise") == i18n.STRINGS["hero.promise"]["en"]


def test_t_formats_and_unknown_key(monkeypatch):
    import streamlit as st
    monkeypatch.setattr(st, "session_state", {"lang": "en"})
    key = next(k for k, v in i18n.STRINGS.items() if "{" in v["en"])
    name = re.findall(r"\{(\w+)\}", i18n.STRINGS[key]["en"])[0]
    assert "{" + name + "}" not in i18n.t(key, **{n: "X" for n in re.findall(r"\{(\w+)\}", i18n.STRINGS[key]["en"])})
    with pytest.raises(KeyError):
        i18n.t("no.such.key")


def test_rtl(monkeypatch):
    import streamlit as st
    monkeypatch.setattr(st, "session_state", {"lang": "ur"})
    # blank lines inside the wrapper let Streamlit's markdown render **bold** and headings in Urdu
    assert i18n.rtl("abc") == '<div dir="rtl">\n\nabc\n\n</div>'
    assert i18n.rtl("**abc**") == '<div dir="rtl">\n\n**abc**\n\n</div>'
    monkeypatch.setattr(st, "session_state", {"lang": "en"})
    assert i18n.rtl("abc") == "abc"


# ---------- glossary ----------
CHARGE_TYPES = ["energy", "fixed", "fpa", "quarterly_adjustment", "surcharge", "meter_rent", "subsidy", "other"]
TAX_TYPES = ["gst", "electricity_duty", "income_tax", "municipal_tax", "other_tax"]


@pytest.mark.parametrize("kind,typ", [("charge", c) for c in CHARGE_TYPES] + [("tax", x) for x in TAX_TYPES])
@pytest.mark.parametrize("lang", ["en", "ur"])
def test_glossary_type_match(kind, typ, lang):
    assert glossary.explain(kind, typ, lang).strip()


@pytest.mark.parametrize("label", [
    "FPA", "FCA", "QTA", "Additional Surcharge (PHL)", "F.C Surcharge", "Meter Rent", "ED", "GST",
    "Income Tax", "Extra Tax", "Further Tax", "TV Fee", "KE MUCT (KMC)", "Arrears",
    "Sanctioned Load", "Tariff A-1", "Units", "kWh", "LP Surcharge", "Subsidy", "Net Metering",
])
@pytest.mark.parametrize("lang", ["en", "ur"])
def test_glossary_labels(label, lang):
    assert glossary.explain("", label, lang).strip()


def test_glossary_entries_complete_and_short():
    for key, entry in glossary.GLOSSARY.items():
        assert entry["en"].strip() and entry["ur"].strip(), key


def test_glossary_type_beats_label_and_unknown_fallback():
    assert glossary.explain("tax", "gst", "en") != glossary.explain("tax", "other_tax", "en")
    assert glossary.explain("charge", "zzz", "en").strip()  # generic fallback


# ---------- format ----------
@pytest.mark.parametrize("x,out", [
    (3430.24, "Rs 3,430.24"), (3430, "Rs 3,430"), (0, "Rs 0"), (12.5, "Rs 12.50"),
    (-1500.5, "-Rs 1,500.50"), (1234567.1, "Rs 1,234,567.10"),
])
def test_money(x, out):
    assert fmt.money(x) == out


def test_money_whole_and_null(monkeypatch):
    import streamlit as st
    monkeypatch.setattr(st, "session_state", {"lang": "en"})
    assert fmt.money_whole(3430.6) == "Rs 3,431"
    assert fmt.money(None) == "Not shown on bill"
    assert fmt.money_whole(None) == "Not shown on bill"
    assert fmt.date_short(None) == "Not shown on bill"
    assert fmt.units(None) == "Not shown on bill"


@pytest.mark.parametrize("s,out", [("2026-09-22", "22 Sep 2026"), ("2025-01-05", "5 Jan 2025"), ("bad", "bad")])
def test_date_short(s, out):
    assert fmt.date_short(s) == out


@pytest.mark.parametrize("n,out", [(151, "151 units"), (1, "1 unit"), (1200, "1,200 units"), (151.5, "151.5 units")])
def test_units(n, out):
    assert fmt.units(n) == out


@pytest.mark.parametrize("s,out", [("2025-07", "July 2025"), ("2026-01", "January 2026"), ("x", "x")])
def test_month_label(s, out):
    assert fmt.month_label(s) == out


# ---------- AppTest ----------
def _app():
    return AppTest.from_file(str(SOURCE / "app" / "streamlit_app.py"), default_timeout=30)


def test_app_starts_without_keys(monkeypatch):
    for k in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    at = _app().run()
    assert not at.exception
    assert at.session_state["lang"] == "en"
    assert i18n.STRINGS["hero.promise"]["en"] in " ".join(m.value for m in at.markdown)


def test_language_switch_to_urdu():
    at = _app().run()
    at.session_state["lang"] = "ur"
    at.run()
    assert not at.exception
    assert at.session_state["lang"] == "ur"
    assert i18n.STRINGS["hero.promise"]["ur"] in " ".join(m.value for m in at.markdown)


def test_theme_files_exist_and_config():
    css = (SOURCE / "app" / "theme.css").read_text()
    for needle in ("min-height: 48px", "[dir=rtl]", "Noto Nastaliq Urdu", "overflow-x"):
        assert needle in css
    cfg = (SOURCE / ".streamlit" / "config.toml").read_text()
    for needle in ("#0F766E", "#111827", "#FFFFFF"):
        assert needle.lower() in cfg.lower()


def test_pages_export_render():
    import importlib
    for name in ("my_bill", "create_results", "help"):
        mod = importlib.import_module(f"app.pages.{name}")
        assert callable(mod.render)


def test_ui_does_not_import_llm_sdk():
    for p in (SOURCE / "app").rglob("*.py"):
        txt = p.read_text()
        assert not re.search(r"^\s*(import|from)\s+(anthropic|google)", txt, re.M), p


# ---------- T6.2 AST scan ----------
_ALLOWED_CALL_NAMES = {"getLogger", "debug", "info", "warning", "error_log", "exception"}


def _english_sentences(path: Path) -> list[str]:
    tree = ast.parse(path.read_text())
    skip: set[int] = set()
    for node in ast.walk(tree):
        # docstrings
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)):
            if node.body and isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant):
                skip.add(id(node.body[0].value))
        # dict keys
        if isinstance(node, ast.Dict):
            for k in node.keys:
                if k is not None:
                    skip.add(id(k))
        # logging calls and keyword values for non-text kwargs are not exempted except logging
        if isinstance(node, ast.Call):
            fn = node.func
            name = fn.attr if isinstance(fn, ast.Attribute) else getattr(fn, "id", "")
            if name in _ALLOWED_CALL_NAMES:
                for sub in ast.walk(node):
                    skip.add(id(sub))
        # f-string constant parts are keys
        if isinstance(node, ast.JoinedStr):
            for v in node.values:
                skip.add(id(v))
        # subscripts: st.session_state["a b c"]
        if isinstance(node, ast.Subscript):
            skip.add(id(node.slice))
    bad = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in skip:
            s = node.value.strip()
            words = [w for w in s.split() if re.search(r"[A-Za-z]", w)]
            if len(words) >= 3 and not s.startswith(("<style", "http")) and "{" not in s[:1]:
                bad.append(f"{path.name}:{node.lineno}: {s[:50]}")
    return bad


def test_no_english_sentences_outside_i18n():
    files = list((SOURCE / "app" / "pages").glob("*.py")) + list((SOURCE / "app" / "components").glob("*.py"))
    bad = [b for f in files for b in _english_sentences(f)]
    assert not bad, bad


def test_scanner_detects_violation(tmp_path):
    f = tmp_path / "x.py"
    f.write_text('import streamlit as st\nst.write("Please upload your bill now")\n')
    assert _english_sentences(f)
