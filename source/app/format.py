"""Display formatting for the UI. Null values become the translated 'Not shown on bill'."""
from __future__ import annotations

from datetime import date
from typing import Any

from app.i18n import t

_MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
           "September", "October", "November", "December"]


def not_shown() -> str:
    return t("not_shown")


def _num(x: float | int, decimals: int | None = None) -> str:
    if decimals is not None:
        return f"{x:,.{decimals}f}"
    if isinstance(x, int) or float(x).is_integer() and not isinstance(x, float):
        return f"{int(x):,}"
    if float(x).is_integer():
        return f"{int(x):,}"
    return f"{x:,.2f}"


def money(x: float | int | None) -> str:
    """Rs 3,430.24 (printed decimals kept; whole numbers show none)."""
    if x is None:
        return not_shown()
    sign = "-" if x < 0 else ""
    return f"{sign}Rs {_num(abs(x))}"


def money_whole(x: float | int | None) -> str:
    if x is None:
        return not_shown()
    sign = "-" if x < 0 else ""
    return f"{sign}Rs {round(abs(x)):,}"


def date_short(s: str | None) -> str:
    if s is None:
        return not_shown()
    try:
        d = date.fromisoformat(s)
    except (ValueError, TypeError):
        return str(s)
    return f"{d.day} {_MONTHS[d.month - 1][:3]} {d.year}"


def units(n: float | int | None) -> str:
    if n is None:
        return not_shown()
    label = "unit" if n == 1 else "units"
    return f"{_num(n, 1 if isinstance(n, float) and not n.is_integer() else None)} {label}"


def month_label(s: Any) -> str:
    try:
        y, m = str(s).split("-")[:2]
        return f"{_MONTHS[int(m) - 1]} {int(y)}"
    except (ValueError, IndexError):
        return str(s)
