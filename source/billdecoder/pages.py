"""Merge the per-page readings of a multi-page bill (pure, deterministic).

Rule: for every scalar the first page with a non-null value wins. Two different non-null values
make the field `uncertain` (first value kept, warning added). Printed values are never recalculated.
"""
from __future__ import annotations

import dataclasses
import hashlib
from typing import Any, TypeVar

from billdecoder import level1, validate
from billdecoder.schema import BillResult, ExtendedBill, LEVEL1_KEYS, Printed

T = TypeVar("T")

_SCALARS = tuple(k for k in LEVEL1_KEYS if k not in ("provider", "charges", "taxes"))
_FIRST_LISTS = ("charges", "taxes", "history")
_UNION_LISTS = ("late_payment_lines", "printed_percentages", "rate_lines", "other_printed_amounts",
                "net_metering_evidence", "unreadable_fields")
_QUALITY = ("good", "fair", "poor")


def _has(p: Printed | None) -> bool:
    return p is not None and p.value is not None


def _union(lists: list[list[T]]) -> list[T]:
    out: list[T] = []
    for items in lists:
        for it in items:
            if it not in out:
                out.append(it)
    return out


def _first_optional(values: list[Printed | None]) -> Printed | None:
    for v in values:
        if _has(v):
            return v
    return next((v for v in values if v is not None), None)


def merge_pages(results: list[BillResult]) -> BillResult:
    if len(results) == 1:
        return results[0]
    bills = [r.extended for r in results]
    data: dict[str, Any] = {"is_electricity_bill": True}
    status: dict[str, str] = {}
    warnings = [w for r in results for w in r.warnings]

    # Level 1 scalars and provider
    for name in ("provider", *_SCALARS):
        vals = [(getattr(b, name), r.field_status.get(name, "agreed")) for b, r in zip(bills, results)]
        key = (lambda v: v) if name == "provider" else (lambda v: v.value)
        present = [(v, s) for v, s in vals if (v is not None if name == "provider" else _has(v))]
        if not present:
            data[name] = None if name == "provider" else next(iter(v for v, _ in vals), Printed())
            status[name] = "missing"
            continue
        first, first_status = present[0]
        data[name] = first
        status[name] = first_status
        if any(key(v) != key(first) for v, _ in present[1:]):
            status[name] = "uncertain"
            warnings.append(f"Pages disagree on {name}; kept the value from the first page that shows it.")
    if data["provider"] is not None:
        data["provider_evidence"] = next((b.provider_evidence for b in bills
                                          if b.provider == data["provider"] and b.provider_evidence), None)

    for name in _FIRST_LISTS:
        data[name] = next((getattr(b, name) for b in bills if getattr(b, name)), [])
    for name in _UNION_LISTS:
        data[name] = _union([getattr(b, name) for b in bills])
    data["meter_multiplier"] = _first_optional([b.meter_multiplier for b in bills])
    data["total_fpa"] = _first_optional([b.total_fpa for b in bills])
    data["fpa_month_raw"] = next((b.fpa_month_raw for b in bills if b.fpa_month_raw), None)
    data["image_quality"] = max((b.image_quality for b in bills), key=_QUALITY.index)
    notes = [b.notes_for_reader for b in bills if b.notes_for_reader]
    data["notes_for_reader"] = "\n".join(notes) or None

    merged = ExtendedBill(**data)
    timings: dict[str, Any] = {}
    for r in results:
        for k, v in r.timings.items():
            if isinstance(v, (int, float)):
                timings[k] = round(timings.get(k, 0) + v, 2)
    timings["pages"] = len(results)
    return BillResult(
        extended=merged, level1=level1.project(merged), field_status=status,
        validation=[dataclasses.asdict(c) for c in validate.run_checks(merged)],
        warnings=warnings, models_used=sorted({m for r in results for m in r.models_used}),
        timings=timings, cache_hits=sum(r.cache_hits for r in results),
        image_sha=hashlib.sha256("\n".join(r.image_sha for r in results).encode()).hexdigest())
