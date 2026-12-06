"""Builders for normalized ExtendedBill fixtures used by the Level 2 tests."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from billdecoder.schema import ExtendedBill, HistoryRow, LabelledPercent, LineItem, Printed

GOLDEN_DIR = Path(__file__).resolve().parent.parent / "eval" / "goldens" / "train"


def pr(v: Any) -> Printed:
    """Normalized Printed: raw keeps the printed decimals, value is the number."""
    if v is None:
        return Printed()
    if isinstance(v, str):
        return Printed(raw=v, value=v)
    raw = str(v) if isinstance(v, int) else f"{v:.2f}"
    return Printed(raw=raw, value=v)


def _line(d: dict[str, Any], label: str | None = None) -> LineItem:
    return LineItem(label_as_printed=label, type=d["type"], amount=pr(d["amount"]))


def make_bill(**kw: Any) -> ExtendedBill:
    """Synthetic bill. Scalars may be given as plain values; history as (month, units, amount, payment)."""
    scalars = ("tariff", "sanctioned_load_kw", "bill_month", "reading_date", "issue_date", "due_date",
               "previous_reading", "current_reading", "units_consumed", "total_charges",
               "total_taxes", "current_bill", "arrears", "payable_within_due_date",
               "payable_after_due_date")
    args: dict[str, Any] = {"is_electricity_bill": True}
    for k in scalars:
        if k in kw:
            args[k] = pr(kw.pop(k))
    if "history" in kw:
        args["history"] = [HistoryRow(month=m, units=pr(u), bill_amount=pr(b) if b is not None else None,
                                      payment=pr(p) if p is not None else None)
                           for m, u, b, p in kw.pop("history")]
    args.update(kw)
    return ExtendedBill(**args)


def bill_from_golden(path: str | Path) -> ExtendedBill:
    g = json.loads(Path(path).read_text())
    l1 = g["level1"]
    args: dict[str, Any] = {"is_electricity_bill": True, "provider": l1["provider"]}
    for k in ("tariff", "sanctioned_load_kw", "bill_month", "reading_date", "issue_date", "due_date",
              "previous_reading", "current_reading", "units_consumed", "total_charges",
              "total_taxes", "current_bill", "arrears", "payable_within_due_date",
              "payable_after_due_date"):
        args[k] = pr(l1[k])
    args["charges"] = [_line(c) for c in l1["charges"]]
    args["taxes"] = [_line(t) for t in l1["taxes"]]
    args["history"] = [HistoryRow(month=h["month"], units=pr(h["units"]),
                                  bill_amount=pr(h["bill_amount"]) if h["bill_amount"] is not None else None,
                                  payment=pr(h["payment"]) if h["payment"] is not None else None)
                       for h in g["history"]]
    args["printed_percentages"] = [LabelledPercent(**p) for p in g["printed_percentages"]]
    return ExtendedBill(**args)


def golden_paths() -> list[Path]:
    return sorted(GOLDEN_DIR.glob("*.json"))
