"""Display formatting for answers. Pure functions."""
from __future__ import annotations

import calendar
import re
from datetime import date

from ..schema import Printed

Number = int | float


def _raw_decimals(raw: str | None) -> int | None:
    if not raw:
        return None
    s = raw.strip().replace(",", "")
    if not re.fullmatch(r"-?\(?\d+(\.\d+)?\)?", s):
        return None
    return max(len(s.split(".")[1].rstrip(")")), 2) if "." in s else 0


def money(v: Number, raw: str | None = None, computed: bool = False) -> str:
    """PKR 3,430.24. Printed decimals are kept; computed values always get 2 dp."""
    dec = 2
    if not computed:
        d = _raw_decimals(raw)
        dec = d if d is not None else (0 if isinstance(v, int) else 2)
    body = f"{abs(v):,.{dec}f}"
    return f"-PKR {body}" if v < 0 else f"PKR {body}"


def pmoney(p: Printed) -> str | None:
    """Money text for a printed amount, or None when it has no numeric value."""
    if p.value is None or isinstance(p.value, str):
        return None
    return money(p.value, p.raw)


def units(v: Number) -> str:
    n = round(v, 1)
    body = f"{int(n):,}" if n == int(n) else f"{n:,.1f}"
    return f"{body} unit" if body == "1" else f"{body} units"


def num_units(v: Number) -> str:
    n = round(v, 1)
    return f"{int(n):,}" if n == int(n) else f"{n:,.1f}"


def pct(v: float) -> str:
    return f"{v:.1f}%"


def printed_pct(v: float) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".") + "%"


def month_label(m: str | None) -> str:
    if not m or not re.fullmatch(r"\d{4}-\d{2}", m):
        return m or "an unknown month"
    return f"{calendar.month_name[int(m[5:7])]} {m[:4]}"


def date_label(d: str | None) -> str:
    try:
        x = date.fromisoformat(d or "")
    except ValueError:
        return d or "an unknown date"
    return f"{x.day} {calendar.month_abbr[x.month]} {x.year}"


def join_list(items: list[str]) -> str:
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]
