"""Loads prompt files from source/prompts/. Bump PROMPT_VERSION whenever any prompt file changes."""
from __future__ import annotations

from pathlib import Path

PROMPT_VERSION = "p2"
PROMPTS_DIR = Path(__file__).resolve().parents[1] / "prompts"


def load(name: str) -> str:
    """name like 'extract' or 'providers/ke' (no extension)."""
    path = PROMPTS_DIR / f"{name}.md"
    if not path.is_file():
        raise FileNotFoundError(f"Prompt file not found: {path}")
    return path.read_text(encoding="utf-8")
