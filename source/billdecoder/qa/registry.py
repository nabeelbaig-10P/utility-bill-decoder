"""Registry of known question wordings -> (intent, params). Never holds answer text."""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

REGISTRY_PATH = Path(__file__).with_name("registry.yaml")


def normalize_question(text: str) -> str:
    t = (text or "").lower().replace("'", "").replace("’", "")
    t = re.sub(r"[^\w\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


@lru_cache(maxsize=1)
def load_registry() -> dict[str, tuple[str, dict[str, Any]]]:
    data = yaml.safe_load(REGISTRY_PATH.read_text(encoding="utf-8")) or {}
    return {normalize_question(e["text"]): (e["intent"], dict(e.get("params") or {}))
            for e in data.get("questions", [])}


def lookup(question: str) -> tuple[str, dict[str, Any]] | None:
    hit = load_registry().get(normalize_question(question))
    return (hit[0], dict(hit[1])) if hit else None
