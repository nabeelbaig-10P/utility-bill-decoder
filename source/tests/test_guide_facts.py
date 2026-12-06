"""Fixed truths from the challenge guide's worked example, checked against the pipeline output.

The pipeline is served from the committed cache (or fixtures); no network."""
from pathlib import Path

import pytest

from billdecoder import level1, pipeline
from billdecoder.config import load_settings

BILL = Path(__file__).resolve().parents[2] / "train" / "bills" / "KESC_0008.png"


@pytest.fixture(scope="module")
def result():
    s = load_settings(env_file=None)
    from billdecoder.llm import build_client
    client = build_client(s, use_cache=True)
    try:
        return pipeline.read_bill(BILL.read_bytes(), BILL.name, client=client, settings=s)
    except Exception as e:  # missing cache entry in fake mode
        pytest.fail(f"pipeline output for the guide's example bill is not in the cache: {e}")


def test_header_fields(result):
    l1 = result.level1
    assert l1["provider"] == "KE" and l1["tariff"] == "A1-R" and l1["sanctioned_load_kw"] == 3


def test_taxes_match_guide(result):
    taxes = {t["type"]: t["amount"] for t in result.level1["taxes"]}
    assert taxes == {"gst": 520.21, "electricity_duty": 29.41, "municipal_tax": 20.0}
    assert round(sum(taxes.values()), 2) == 569.62
    assert result.level1["total_taxes"] == 569.62


def test_current_bill_and_split(result):
    assert result.level1["current_bill"] == 3430.24
    pct = {p.label.lower(): p.percent for p in result.extended.printed_percentages}
    assert sorted(pct.values()) == [16.61, 83.39]


def test_units_and_history(result):
    assert result.level1["units_consumed"] == 151
    hist = [h for h in result.extended.history if h.units is not None and h.units.value is not None]
    units = {h.month: h.units.value for h in hist}
    assert units.get("2025-07") == 239 and units.get("2025-08") == 203
    previous = [h for h in hist if h.month != "2026-04"]
    assert len(previous) == 12
    assert sorted(m for m, u in units.items() if u > 200 and m != "2026-04") == ["2025-07", "2025-08"]


def test_total_charges_arithmetic(result):
    assert round(3430.24 - 569.62, 2) == 2860.62
    assert result.level1["total_charges"] == 2860.62
