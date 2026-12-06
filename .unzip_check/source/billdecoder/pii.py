"""Remove personal identifiers from any text shown to users."""
from __future__ import annotations

import re

_CNIC = re.compile(r"\b\d{5}-\d{7}-\d\b")
_LONG_DIGITS = re.compile(r"(?<![\d,.])\d{10,}(?![\d,])")
_LABELLED = re.compile(
    r"\b(reference|ref|account|a/c|consumer|customer|meter)\s*(number|no\.?|num|#|id)\s*[:\-]?\s*[^.;\n]*",
    re.IGNORECASE)


def scrub(text: str) -> str:
    """Drop CNICs, long digit runs and anything following 'reference/account/consumer/meter number' labels."""
    text = _LABELLED.sub(lambda m: f"{m.group(1)} {m.group(2)}: [removed]", text)
    text = _CNIC.sub("[removed]", text)
    return _LONG_DIGITS.sub("[removed]", text)
