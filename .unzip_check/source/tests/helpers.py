"""Test helpers: build ExtendedBill fixtures from golden files."""
from __future__ import annotations

import json
from pathlib import Path

from billdecoder.schema import ExtendedBill, HistoryRow, LineItem, Printed

GOLDEN_DIR = Path(__file__).resolve().parents[1] / "eval" / "goldens" / "train"
SCALARS = ("tariff", "sanctioned_load_kw", "bill_month", "reading_date", "issue_date", "due_date",
           "previous_reading", "current_reading", "units_consumed", "total_charges", "total_taxes",
           "current_bill", "arrears", "payable_within_due_date", "payable_after_due_date")


def _raw(v: object) -> Printed:
    return Printed(raw=None if v is None else str(v), value=None)


def bill_from_golden(path: str | Path) -> ExtendedBill:
    """Raw strings only (value=None), so materialize() is exercised."""
    g = json.loads(Path(path).read_text())
    l1 = g["level1"]
    kw: dict = {k: _raw(l1.get(k)) for k in SCALARS}
    kw["charges"] = [LineItem(type=c["type"], amount=_raw(c["amount"])) for c in l1.get("charges") or []]
    kw["taxes"] = [LineItem(type=c["type"], amount=_raw(c["amount"])) for c in l1.get("taxes") or []]
    kw["history"] = [HistoryRow(month_raw=h.get("month"),
                                units=_raw(h["units"]) if h.get("units") is not None else None)
                     for h in g.get("history") or []]
    return ExtendedBill(is_electricity_bill=True, provider=l1.get("provider"), **kw)


def golden_paths() -> list[Path]:
    return sorted(GOLDEN_DIR.glob("*.json"))
