"""Projection of a materialized ExtendedBill to the 18 Level 1 guide keys."""
from __future__ import annotations

import json
from typing import Any

from .schema import LEVEL1_KEYS, ExtendedBill, LineItem


def _val(bill: ExtendedBill, name: str) -> Any:
    return getattr(bill, name).value


def _entries(items: list[LineItem]) -> list[dict[str, Any]]:
    out = []
    for i in items:
        a = i.amount.value
        if a is None or a == 0:
            continue
        if i.type == "subsidy":  # guide 5.4: subsidy and relief lines are recorded as negative
            a = -abs(a)
        out.append({"type": i.type, "amount": a})
    return out


def project(bill: ExtendedBill) -> dict[str, Any]:
    """Values come from ``Printed.value`` (call materialize first). Never recalculated."""
    d: dict[str, Any] = {k: _val(bill, k) for k in LEVEL1_KEYS
                         if k not in ("provider", "charges", "taxes")}
    d["provider"] = bill.provider
    d["charges"] = _entries(bill.charges)
    d["taxes"] = _entries(bill.taxes)
    return {k: d[k] for k in LEVEL1_KEYS}


def to_csv_cell(d: dict[str, Any]) -> str:
    return json.dumps(d, ensure_ascii=False, separators=(",", ":"))
