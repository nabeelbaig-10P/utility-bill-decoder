"""Free-form answerer for questions no registry entry or intent covers.

The model sees only extracted values (no image). A JSON protocol (no provider tool-calling) lets it ask for
calculations; `calculator.evaluate` runs them. Every number in the final answer must be grounded in the
bill data, the question or a calculator result, otherwise one retry and then a safe answer.
"""
from __future__ import annotations

import dataclasses
import json
import re
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

from .. import facts as facts_mod
from .. import pii, prompts
from ..schema import Answer, BillResult, ExtendedBill
from . import calculator
from .handlers import HANDLERS, Intent
from .templates import render

MAX_STEPS = 5
FALLBACK_PREFIX = "I can't answer that exactly from this bill's printed numbers."
SAFE_PREFIX = "I can't answer that reliably from this bill. Here is what the bill shows:"
PII_REFUSAL = ("I can't share personal details such as names, addresses or ID, account, reference or meter "
               "numbers. I can help with the amounts, units, charges, taxes and dates on your bill.")
OFF_TOPIC_REFUSAL = ("I can only answer questions about your electricity bill. Ask me about your amounts, "
                     "units, charges, taxes or due date.")

_PII_REQUEST = re.compile(
    r"\bcnic\b|\bnic\b|national\s+id|\bphone\b|\bmobile\s+number\b"
    r"|\b(account|reference|ref|consumer|customer|meter|connection)\s*(number|no\b|num\b|id\b|#)"
    r"|\b(my|the|our|customer|consumer|account\s+holder)(?:'s)?\s+(?:\w+\s+)?(name|address)\b"
    r"|\bwho\s+(am\s+i|owns)\b|\bwhere\s+do\s+i\s+live\b",
    re.IGNORECASE)

_MONTH = (r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|"
          r"sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b")
_YEAR = r"(?:19|20)\d{2}"
_DATE_PATTERNS = [
    re.compile(rf"\b\d{{1,2}}(?:st|nd|rd|th)?\s+{_MONTH}\.?(?:[\s,\-']+\d{{2,4}})?", re.I),
    re.compile(rf"\b{_MONTH}\.?[\s\-,']*(?:\d{{1,2}}[\s,\-]+{_YEAR}\b|{_YEAR}\b|\d{{1,2}}\b)", re.I),
    re.compile(r"\b\d{4}-\d{1,2}(?:-\d{1,2})?\b"),
    re.compile(r"\b\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}\b"),
    re.compile(r"\b\d+(?:st|nd|rd|th)\b", re.I),
    re.compile(r"\b\d{1,2}\s*(?:-\s*)?(?:months?|years?)\b", re.I),
]
_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def json_schema() -> dict:
    """Union-free: sentinels ("" ) stand in for null."""
    props = {
        "action": {"type": "string", "enum": ["calculate", "answer"]},
        "expression": {"type": "string"},
        "answer_text": {"type": "string"},
        "estimate": {"type": "boolean"},
        "numbers_used": {"type": "array", "items": {"type": "string"}},
        "on_topic": {"type": "boolean"},
    }
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


# ---------------------------------------------------------------- number grounding
def _to_decimal(tok: str) -> Decimal | None:
    tok = tok.replace(",", "").rstrip(".")
    try:
        return abs(Decimal(tok))
    except InvalidOperation:
        return None


def numbers_in(text: str, *, strip_dates: bool = False) -> list[Decimal]:
    if strip_dates:
        for pat in _DATE_PATTERNS:
            text = pat.sub(" ", text)
    out = []
    for m in _NUMBER.finditer(text):
        d = _to_decimal(m.group(0))
        if d is not None:
            out.append(d)
    return out


def _decimals(d: Decimal) -> int:
    return max(0, -d.as_tuple().exponent)  # type: ignore[operator]


def _matches(n: Decimal, a: Decimal) -> bool:
    if n == a:
        return True
    d = _decimals(n)
    if _decimals(a) <= d:
        return False
    q = Decimal(1).scaleb(-d)
    return n in (a.quantize(q, rounding=ROUND_HALF_UP), a.quantize(q, rounding=ROUND_HALF_EVEN))


def ungrounded_numbers(answer_text: str, allowed: list[Decimal]) -> list[str]:
    pool = list(allowed) + [a * 100 for a in allowed if a < 1]
    bad = []
    for tok in _NUMBER.finditer(_strip_dates(answer_text)):
        n = _to_decimal(tok.group(0))
        if n is None:
            continue
        if not any(_matches(n, a) for a in pool):
            bad.append(tok.group(0).rstrip(","))
    return bad


def _strip_dates(text: str) -> str:
    for pat in _DATE_PATTERNS:
        text = pat.sub(" ", text)
    return text


# ---------------------------------------------------------------- context
def _printed(p: Any) -> Any:
    return None if p is None or (p.raw is None and p.value is None) else (p.raw if p.raw is not None else p.value)


def _lines(items: list) -> list[str]:
    return [f"{i.label_as_printed or i.type} ({i.type}): {_printed(i.amount)}" for i in items]


def bill_facts_text(bill: ExtendedBill) -> str:
    out: list[str] = []
    out.append("Charges: " + ("; ".join(_lines(bill.charges)) or "none printed"))
    out.append("Taxes: " + ("; ".join(_lines(bill.taxes)) or "none printed"))
    if bill.history:
        out.append("History (month, units, bill amount, payment):")
        for h in bill.history:
            out.append(f"  {h.month or h.month_raw}: units {_printed(h.units)}, bill {_printed(h.bill_amount)}, "
                       f"payment {_printed(h.payment)}")
    if bill.late_payment_lines:
        out.append("Late payment lines: " + "; ".join(
            f"{x.label}: {_printed(x.amount)} {x.date_raw or ''}".strip() for x in bill.late_payment_lines))
    if bill.printed_percentages:
        out.append("Printed percentages: " + "; ".join(f"{x.label}: {x.percent}%" for x in bill.printed_percentages))
    if bill.rate_lines:
        out.append("Rate lines: " + "; ".join(
            f"{x.label}: rate {_printed(x.rate) if x.rate else None}, units {_printed(x.units) if x.units else None}"
            for x in bill.rate_lines))
    if bill.other_printed_amounts:
        out.append("Other printed amounts: " + "; ".join(
            f"{x.label}: {_printed(x.amount)}" for x in bill.other_printed_amounts))
    if bill.total_fpa is not None:
        out.append(f"Total FPA: {_printed(bill.total_fpa)} (month printed: {bill.fpa_month_raw})")
    if bill.net_metering_evidence:
        out.append("Net metering evidence: " + "; ".join(bill.net_metering_evidence))
    if bill.unreadable_fields:
        out.append("Not readable or not shown: " + ", ".join(bill.unreadable_fields))
    return "\n".join(out)


def _clean(o: Any) -> Any:
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items() if v is not None and v != [] and v != ""}
    if isinstance(o, list):
        return [_clean(v) for v in o]
    return o


def facts_dict(bill: ExtendedBill) -> dict:
    return _clean(dataclasses.asdict(facts_mod.compute(bill)))


def glossary_text(bill: ExtendedBill) -> str:
    try:
        from app import glossary  # plain-language wording shared with the UI
    except Exception:  # noqa: BLE001 - glossary is optional context
        return ""
    seen: dict[str, str] = {}
    for kind, items in (("charge", bill.charges), ("tax", bill.taxes)):
        for i in items:
            seen.setdefault(i.type, glossary.explain(kind, i.type, "en"))
    seen.setdefault("arrears", glossary.explain("", "arrears", "en"))
    return "\n".join(f"- {k}: {v}" for k, v in seen.items())


def build_context(result: BillResult) -> tuple[str, str]:
    """Return (data text the model sees, glossary text). Numbers come from the first only."""
    bill = result.extended
    data = ("## Level 1 values (as printed)\n" + json.dumps(result.level1, ensure_ascii=False, default=str)
            + "\n\n## Key facts from the bill\n" + bill_facts_text(bill)
            + "\n\n## Computed facts (derived from the values above)\n"
            + json.dumps(facts_dict(bill), ensure_ascii=False, default=str))
    return data, glossary_text(bill)


# ---------------------------------------------------------------- answers
def summary_text(bill: ExtendedBill) -> str:
    try:
        data = HANDLERS[Intent.bill_summary](bill, facts_mod.compute(bill), {})
        return render(Intent.bill_summary, data, bill)
    except Exception:  # noqa: BLE001
        return "The bill doesn't show enough to summarise."


def safe_answer(result: BillResult, intent: str = "other") -> Answer:
    return Answer(text=pii.scrub(f"{SAFE_PREFIX} {summary_text(result.extended)}"), answer_kind="not_available",
                  steps=[], fields_used=[], intent=intent, source="fallback")


def _refusal(text: str) -> Answer:
    return Answer(text=text, answer_kind="not_available", steps=[], fields_used=[], intent="other",
                  source="fallback")


def is_pii_request(question: str) -> bool:
    return bool(_PII_REQUEST.search(question))


def _prompt(data: str, glossary: str, question: str, transcript: list[str], feedback: str | None) -> str:
    parts = [prompts.load("fallback_answer").rstrip(), "## Bill data\n" + data]
    if glossary:
        parts.append("## Plain-language meanings (no numbers in them)\n" + glossary)
    parts.append("## Question\n" + question.strip()[:500])
    if transcript:
        parts.append("## Calculator results so far\n" + "\n".join(transcript))
    if feedback:
        parts.append("## Correction\n" + feedback)
    return "\n\n".join(parts) + "\n"


def _validate(resp: Any) -> dict:
    if not isinstance(resp, dict) or resp.get("action") not in ("calculate", "answer"):
        raise ValueError("fallback model returned an unusable response")
    return resp


def answer_free_form(result: BillResult, question: str, *, client: Any, settings: Any) -> Answer:
    if is_pii_request(question):
        return _refusal(PII_REFUSAL)
    data, glossary = build_context(result)
    allowed = numbers_in(data) + numbers_in(question)
    transcript: list[str] = []
    feedback: str | None = None
    retried = False
    for step in range(MAX_STEPS):
        prompt = _prompt(data, glossary, question, transcript, feedback)
        resp = _validate(client.generate_json(
            task="fallback_qa", prompt=prompt, images=[], json_schema=json_schema(),
            spec=settings.fallback_qa_model, run_index=step, prompt_files=["fallback_answer.md"]))
        if resp["action"] == "calculate":
            expr = str(resp.get("expression", ""))
            try:
                value = calculator.evaluate(expr)
                transcript.append(f"{expr} = {value:g}")
                allowed.extend(numbers_in(f"{value:.10f}".rstrip("0").rstrip(".")))
                allowed.append(Decimal(str(round(value, 6))).copy_abs())
            except ValueError as e:
                transcript.append(f"{expr} -> error: {e}")
            continue
        if resp.get("on_topic") is False:
            return _refusal(OFF_TOPIC_REFUSAL)
        text = str(resp.get("answer_text", "")).strip()
        bad = ungrounded_numbers(text, allowed) if text else ["(empty answer)"]
        if not bad:
            return Answer(text=pii.scrub(text), answer_kind="estimate" if resp.get("estimate") else "exact",
                          steps=list(transcript), fields_used=[str(x) for x in resp.get("numbers_used", [])],
                          intent="other", source="fallback")
        if retried:
            break
        retried = True
        feedback = ("Your previous answer used numbers that are not in the bill data, the question or a "
                    "calculator result: " + ", ".join(bad) + ". Answer again using only grounded numbers "
                    "(use the calculator for any new number), or say the bill doesn't show it.")
    return safe_answer(result)
