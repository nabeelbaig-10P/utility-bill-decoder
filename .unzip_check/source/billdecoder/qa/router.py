"""Question -> intent (registry first, then an LLM router) -> deterministic handler -> answer text."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .. import facts as facts_mod
from .. import pii, prompts
from ..schema import Answer, BillResult
from . import fallback as fallback_mod
from . import registry
from .handlers import HANDLERS, Intent
from .templates import render

MIN_CONFIDENCE = 0.6
_INTENTS = [i.value for i in Intent]
FALLBACK_PREFIX = "I can't answer that exactly from this bill's printed numbers."


@dataclass
class RouteDecision:
    intent: str
    params: dict[str, Any] = field(default_factory=dict)
    confidence: float = 1.0
    source: str = "registry"  # registry | router | fallback


def route_json_schema() -> dict:
    """Union-free: sentinels ("" / -1 / "unknown") stand in for null."""
    props = {
        "intent": {"type": "string", "enum": _INTENTS},
        "threshold": {"type": "number"},
        "direction": {"type": "string", "enum": ["above", "below", ""]},
        "months": {"type": "integer"},
        "units": {"type": "number"},
        "label": {"type": "string"},
        "include_current": {"type": "string", "enum": ["yes", "no", "unknown"]},
        "confidence": {"type": "number"},
    }
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


def _params(data: dict) -> dict[str, Any]:
    p: dict[str, Any] = {}
    if isinstance(data.get("threshold"), (int, float)) and data["threshold"] >= 0:
        p["threshold"] = data["threshold"]
    if data.get("direction") in ("above", "below"):
        p["direction"] = data["direction"]
    if isinstance(data.get("months"), int) and data["months"] > 0:
        p["months"] = data["months"]
    if isinstance(data.get("units"), (int, float)) and data["units"] >= 0:
        p["units"] = data["units"]
    if isinstance(data.get("label"), str) and data["label"].strip():
        p["label"] = data["label"].strip()
    if data.get("include_current") in ("yes", "no"):
        p["include_current"] = data["include_current"] == "yes"
    return p


def route(question: str, *, client: Any, settings: Any, use_cache: bool = True) -> RouteDecision:
    hit = registry.lookup(question)
    if hit:
        return RouteDecision(hit[0], hit[1], 1.0, "registry")
    prompt = prompts.load("router").rstrip() + f"\n\nQuestion: {question.strip()[:500]}\n"
    try:
        data = client.generate_json(task="route", prompt=prompt, images=[], json_schema=route_json_schema(),
                                    spec=settings.router_model, run_index=0, prompt_files=["router.md"])
        conf = float(data.get("confidence", 0))
        intent = data.get("intent")
    except Exception:  # noqa: BLE001 - never fail on a question
        return RouteDecision("other", {}, 0.0, "fallback")
    if intent not in _INTENTS or intent == "other" or conf < MIN_CONFIDENCE:
        return RouteDecision("other", {}, conf, "router")
    return RouteDecision(intent, _params(data), conf, "router")


def answer(result: BillResult, question: str, *, use_cache: bool = True, client: Any = None,
           settings: Any = None) -> Answer:
    bill = result.extended
    decision = None
    if registry.lookup(question) is None:
        if settings is None:
            from ..config import load_settings
            settings = load_settings()
        if client is None:
            from ..pipeline import _make_client
            client = _make_client(settings, use_cache)
    try:
        decision = route(question, client=client, settings=settings, use_cache=use_cache)
        intent, params, source = decision.intent, decision.params, decision.source
        fallback = intent == "other"
        if fallback:
            try:  # free-form answerer; any model error drops to the safe summary below
                return fallback_mod.answer_free_form(result, question, client=client, settings=settings)
            except Exception:  # noqa: BLE001
                pass
        if fallback:
            intent, source = "bill_summary", "fallback"
        enum = Intent(intent)
        handler = HANDLERS.get(enum)
        if handler is None:
            raise LookupError(intent)
        data = handler(bill, facts_mod.compute(bill), params)
        text = render(enum, data, bill)
        if fallback:
            text = f"{FALLBACK_PREFIX} Here is what the bill shows: {text}"
        return Answer(text=pii.scrub(text), answer_kind="partial" if fallback else data.answer_kind,
                      steps=list(data.steps), fields_used=list(data.fields_used),
                      intent="other" if fallback else intent, source=source)
    except Exception:  # noqa: BLE001 - answering must never raise
        return Answer(text=f"{FALLBACK_PREFIX} The bill doesn't show enough to answer this question.",
                      answer_kind="not_available", steps=[], fields_used=[], intent="other", source="fallback")
