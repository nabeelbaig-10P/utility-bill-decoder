"""Field-by-field consensus of several readings of one bill. Pure and deterministic.

Candidates must already be normalized (Printed.value filled). candidates[0] is the primary reader.
Order of resolution: agreed -> math_resolved -> reread_resolved (strict majority of all readings)
-> uncertain (primary's reading). Checks never overwrite values; they only pick between readings.
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from pydantic import BaseModel

from .schema import ExtendedBill, FieldStatus, Printed

SCALAR_FIELDS: tuple[str, ...] = (
    "tariff", "sanctioned_load_kw", "bill_month", "reading_date", "issue_date", "due_date",
    "previous_reading", "current_reading", "units_consumed", "total_charges", "total_taxes",
    "current_bill", "arrears", "payable_within_due_date", "payable_after_due_date",
)
LIST_FIELDS: tuple[str, ...] = ("charges", "taxes", "history")
LEVEL1_FIELDS: tuple[str, ...] = SCALAR_FIELDS + LIST_FIELDS + ("provider",)
_TOTAL_OF = {"charges": "total_charges", "taxes": "total_taxes"}
_TOL = 1.0


class MergeResult(BaseModel):
    bill: ExtendedBill
    field_status: dict[str, FieldStatus]
    disputed: list[str]
    notes: list[str]


def _key(bill: ExtendedBill, f: str) -> Any:
    """Hashable comparison key of one field of one reading."""
    if f == "provider":
        return bill.provider
    if f in ("charges", "taxes"):
        return tuple((i.type, i.amount.value) for i in getattr(bill, f))
    if f == "history":
        return tuple((h.month, h.units.value if h.units else None) for h in bill.history)
    return getattr(bill, f).value


def _empty(k: Any) -> bool:
    return k is None or k == ()


def _distinct(keys: list[Any]) -> list[Any]:
    out: list[Any] = []
    for k in keys:
        if k not in out:
            out.append(k)
    return out


def _vote(keys: list[Any]) -> Any | None:
    """Strict-majority key over all readings, else None (None is also a legal key, so use sentinel)."""
    for k in _distinct(keys):
        if keys.count(k) * 2 > len(keys):
            return (k,)
    return None


def _write(dst: ExtendedBill, f: str, src: ExtendedBill) -> None:
    if f == "provider":
        dst.provider = src.provider
    elif f in LIST_FIELDS:
        setattr(dst, f, [x.model_copy(deep=True) for x in getattr(src, f)])
    else:
        setattr(dst, f, getattr(src, f).model_copy(deep=True))


def _math_pick(f: str, keys: list[Any], readings: list[ExtendedBill], work: ExtendedBill,
               check_fn: Callable[[ExtendedBill], list]) -> int | None:
    """Index into `distinct` keys of the unique reading that passes strictly more related checks."""
    distinct = _distinct(keys)
    scores: list[tuple[int, int]] = []
    for k in distinct:
        src = readings[keys.index(k)]
        trial = work.model_copy(deep=True)
        _write(trial, f, src)
        passed = failed = 0
        for c in check_fn(trial):
            if f in c.fields:
                if c.passed is True:
                    passed += 1
                elif c.passed is False:
                    failed += 1
        scores.append((passed, failed))
    best = [i for i, (p, fl) in enumerate(scores)
            if all(p > p2 and fl <= fl2 for j, (p2, fl2) in enumerate(scores) if j != i)]
    return best[0] if len(best) == 1 else None


def _sum_pick(f: str, keys: list[Any], work: ExtendedBill) -> int | None:
    total_f = _TOTAL_OF.get(f)
    if total_f is None:
        return None
    total = getattr(work, total_f).value
    if not isinstance(total, (int, float)):
        return None
    distinct = _distinct(keys)
    ok = [i for i, k in enumerate(distinct)
          if k and all(isinstance(a, (int, float)) for _, a in k)
          and abs(sum(a for _, a in k) - total) <= _TOL]
    return ok[0] if len(ok) == 1 else None


def merge(candidates: list[ExtendedBill], *,
          check_fn: Callable[[ExtendedBill], list] | None = None,
          reread_fn: Callable[[list[str]], list[ExtendedBill]] | None = None) -> MergeResult:
    if not candidates:
        raise ValueError("merge() needs at least one candidate")
    if check_fn is None:
        from .validate import run_checks as check_fn  # lazy: avoids import cycle / ordering
    primary = candidates[0]
    work = primary.model_copy(deep=True)
    status: dict[str, FieldStatus] = {}
    chosen: dict[str, ExtendedBill] = {}   # field -> reading whose value wins
    notes: list[str] = []
    open_fields: list[str] = []

    def keys_of(f: str) -> list[Any]:
        return [_key(c, f) for c in candidates]

    def settle(f: str, idx: int, st: FieldStatus, keys: list[Any], pool: list[ExtendedBill]) -> None:
        src = pool[keys.index(_distinct(keys)[idx])] if idx >= 0 else pool[0]
        chosen[f] = src
        status[f] = st
        _write(work, f, src)

    # phase 1: agreed / math_resolved (scalars first so list sums use merged totals)
    for f in SCALAR_FIELDS + ("provider",) + LIST_FIELDS:
        keys = keys_of(f)
        if len(_distinct(keys)) == 1:
            chosen[f] = primary
            status[f] = "missing" if _empty(keys[0]) else "agreed"
            _write(work, f, primary)
            continue
        if f in LIST_FIELDS:
            pick = _sum_pick(f, keys, work)
        elif f == "provider":
            pick = None
        else:
            pick = _math_pick(f, keys, candidates, work, check_fn)
        if pick is not None:
            settle(f, pick, "math_resolved", keys, candidates)
        else:
            open_fields.append(f)

    disputed = [f for f in LEVEL1_FIELDS if f in open_fields or status.get(f) == "math_resolved"]

    # phase 2: blind re-read of everything still open, majority over all readings
    rereads: list[ExtendedBill] = []
    if open_fields and reread_fn is not None:
        rereads = list(reread_fn(list(open_fields)))
    pool = candidates + rereads
    for f in open_fields:
        keys = [_key(c, f) for c in pool]
        win = _vote(keys) if rereads else None
        if win is not None:
            settle(f, _distinct(keys).index(win[0]), "reread_resolved", keys, pool)
            continue
        # tie (or no re-read available): primary's reading; null-vs-value without re-read keeps primary's
        chosen[f] = primary
        status[f] = "uncertain"
        _write(work, f, primary)
        notes.append(f"{f}: readings disagree; kept primary reader's value")

    # winner raw text: carry the winning reading's raw for scalars
    for f in SCALAR_FIELDS:
        src = chosen.get(f)
        if src is not None and isinstance(getattr(work, f), Printed):
            setattr(work, f, getattr(src, f).model_copy(deep=True))

    return MergeResult(bill=work, field_status=status, disputed=disputed, notes=notes)
