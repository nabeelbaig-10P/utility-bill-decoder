"""Deterministic normalization of printed strings (pure functions, no I/O).

The LLM readers return text exactly as printed; everything here turns that text
into canonical values. Nothing is ever rounded or recalculated. Anything that
cannot be parsed unambiguously becomes ``None``.
"""
from __future__ import annotations

import calendar
import re

Number = int | float

# Urdu (Extended Arabic-Indic) and Arabic-Indic digits and separators -> ASCII.
_DIGIT_MAP = {ord(c): str(i) for i, c in enumerate("۰۱۲۳۴۵۶۷۸۹")}
_DIGIT_MAP.update({ord(c): str(i) for i, c in enumerate("٠١٢٣٤٥٦٧٨٩")})
_DIGIT_MAP[ord("٫")] = "."  # Arabic decimal separator
_DIGIT_MAP[ord("٬")] = ","  # Arabic thousands separator
_DIGIT_MAP[ord("−")] = "-"  # unicode minus sign

_NULL_WORDS = {"", "-", "N/A", "NA", "NIL", "NULL", "NONE"}
_PLAIN_NUMBER = re.compile(r"\d+(?:\.\d+)?|\.\d+")


def _ascii_digits(text: str) -> str:
    return text.translate(_DIGIT_MAP)


def parse_amount(raw: str | None) -> Number | None:
    """Parse a printed money amount. Int if no decimals were printed, else float."""
    if raw is None:
        return None
    text = _ascii_digits(str(raw)).strip().upper()
    if text in _NULL_WORDS:
        return None
    text = re.sub(r"/-", "", text)
    text = re.sub(r"(?:RS|PKR)\.?", "", text)
    text = re.sub(r"[\s,]", "", text)
    negative = False
    if text.startswith("(") and text.endswith(")"):
        negative, text = True, text[1:-1]
    if text.endswith("CR"):
        negative, text = True, text[:-2]
    if text.startswith("-"):
        negative, text = True, text[1:]
    if text.endswith("-"):
        negative, text = True, text[:-1]
    if not _PLAIN_NUMBER.fullmatch(text):
        return None
    value: Number = float(text) if "." in text else int(text)
    return -value if negative else value


def parse_number(raw: str | None) -> Number | None:
    """Readings, units and similar plain numbers (same rules as amounts)."""
    return parse_amount(raw)


def parse_load_kw(raw: str | None) -> Number | None:
    """Sanctioned load such as '3 kW', '3.0KW', '5', 'Sanc Load 10'."""
    if raw is None:
        return None
    match = re.search(r"\d[\d,]*(?:\.\d+)?", _ascii_digits(str(raw)))
    return parse_number(match.group()) if match else None


_MONTH_NAMES = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11,
    "december": 12,
    # Urdu
    "جنوری": 1, "فروری": 2, "مارچ": 3, "اپریل": 4, "مئی": 5, "جون": 6,
    "جولائی": 7, "اگست": 8, "ستمبر": 9, "اکتوبر": 10, "نومبر": 11, "دسمبر": 12,
}
_MONTH_ABBR = {name[:3]: n for name, n in _MONTH_NAMES.items() if name.isascii()}
_MONTH_ABBR["sept"] = 9

_SEP = r"[\s\-/.,]*"
_WORD = r"([^\W\d_]+)"
_YEAR = r"(\d{4}|\d{2})"


def _month_number(word: str) -> int | None:
    w = word.lower()
    return _MONTH_NAMES.get(w) or _MONTH_ABBR.get(w)


def _year(text: str) -> int:
    return int(text) if len(text) == 4 else 2000 + int(text)


def _clean_date_text(raw: str | None) -> str | None:
    if raw is None:
        return None
    text = _ascii_digits(str(raw)).strip()
    if not text:
        return None
    return re.sub(r"(?<=\d)(?:st|nd|rd|th)\b", "", text, flags=re.IGNORECASE)


def _iso_date(year: int, month: int, day: int) -> str | None:
    if not (1 <= month <= 12) or year < 1:
        return None
    if not (1 <= day <= calendar.monthrange(year, month)[1]):
        return None
    return f"{year:04d}-{month:02d}-{day:02d}"


def parse_date(raw: str | None) -> str | None:
    """Return 'YYYY-MM-DD' or None. Numeric day/month order is DD/MM."""
    text = _clean_date_text(raw)
    if text is None:
        return None
    if m := re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", text):
        return _iso_date(int(m[1]), int(m[2]), int(m[3]))
    if m := re.fullmatch(rf"(\d{{1,2}})[/.\-](\d{{1,2}})[/.\-]{_YEAR}", text):
        return _iso_date(_year(m[3]), int(m[2]), int(m[1]))
    if m := re.fullmatch(rf"(\d{{1,2}}){_SEP}{_WORD}{_SEP}{_YEAR}", text):
        month = _month_number(m[2])
        return _iso_date(_year(m[3]), month, int(m[1])) if month else None
    return None


def parse_month(raw: str | None) -> str | None:
    """Return 'YYYY-MM' or None."""
    text = _clean_date_text(raw)
    if text is None:
        return None
    month: int | None
    if m := re.fullmatch(r"(\d{4})[/\-](\d{1,2})", text):
        year, month = int(m[1]), int(m[2])
    elif m := re.fullmatch(rf"(\d{{1,2}})[/.\-\s]{_YEAR}", text):
        year, month = _year(m[2]), int(m[1])
    elif m := re.fullmatch(rf"{_WORD}{_SEP}{_YEAR}", text):
        year, month = _year(m[2]), _month_number(m[1])
    else:
        return None
    if month is None or not (1 <= month <= 12):
        return None
    return f"{year:04d}-{month:02d}"


def clean_tariff(raw: str | None) -> str | None:
    """Tariff exactly as printed; only outer whitespace is trimmed."""
    if raw is None:
        return None
    text = str(raw).strip()
    return text or None
