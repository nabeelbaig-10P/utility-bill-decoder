"""Settings from environment and .env only. Never imports Streamlit."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

SOURCE_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = SOURCE_DIR.parent
PROVIDERS = ("google", "anthropic")
_KEY_VARS = {"google": "GOOGLE_API_KEY", "anthropic": "ANTHROPIC_API_KEY"}


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class ModelSpec:
    provider: str
    model: str

    def __str__(self) -> str:
        return f"{self.provider}:{self.model}"


def parse_model_spec(text: str) -> ModelSpec:
    t = (text or "").strip()
    provider, sep, model = t.partition(":")
    if not sep or provider not in PROVIDERS or not model.strip(":") or ":" in model.strip(":"):
        raise ConfigError(f"Bad model spec {text!r}: use provider:model with provider in {PROVIDERS}")
    return ModelSpec(provider, model.strip(":"))


def _bool(name: str, raw: str) -> bool:
    v = raw.strip().lower()
    if v in ("1", "true", "yes", "on"):
        return True
    if v in ("0", "false", "no", "off"):
        return False
    raise ConfigError(f"{name} must be true or false, got {raw!r}")


def _pos_int(name: str, raw: str) -> int:
    try:
        n = int(raw)
    except ValueError:
        raise ConfigError(f"{name} must be a whole number, got {raw!r}") from None
    if n < 1:
        raise ConfigError(f"{name} must be at least 1, got {n}")
    return n


@dataclass(frozen=True)
class Settings:
    extractor_a: ModelSpec
    extractor_b: ModelSpec
    router_model: ModelSpec
    fallback_qa_model: ModelSpec
    llm_backend: str
    use_cache: bool
    self_consistency_runs: int
    gemini_media_resolution: str
    max_parallel_bills: int
    log_level: str
    cache_dir: Path
    logs_dir: Path
    prompts_dir: Path
    templates_dir: Path
    bills_dir: Path
    output_dir: Path
    fixtures_dir: Path
    _keys: dict = field(default_factory=dict, repr=False, compare=False)

    def has_key(self, provider: str) -> bool:
        return bool(self._keys.get(provider))

    def api_key(self, provider: str) -> str:
        return self._keys.get(provider, "")


def load_settings(env_file: str | Path | None = SOURCE_DIR / ".env") -> Settings:
    if env_file is not None:
        load_dotenv(env_file, override=False)
    g = os.environ.get

    backend = g("LLM_BACKEND", "live").strip().lower()
    if backend not in ("live", "fake"):
        raise ConfigError(f"LLM_BACKEND must be live or fake, got {backend!r}")
    res = g("GEMINI_MEDIA_RESOLUTION", "high").strip().lower()
    if res not in ("low", "medium", "high", "ultra_high"):
        raise ConfigError(f"GEMINI_MEDIA_RESOLUTION must be low, medium, high or ultra_high, got {res!r}")

    return Settings(
        extractor_a=parse_model_spec(g("EXTRACTOR_A", "google:gemini-3.1-pro-preview")),
        extractor_b=parse_model_spec(g("EXTRACTOR_B", "anthropic:claude-opus-5-5")),
        router_model=parse_model_spec(g("ROUTER_MODEL", "anthropic:claude-sonnet-5-5")),
        fallback_qa_model=parse_model_spec(g("FALLBACK_QA_MODEL", "anthropic:claude-opus-5-5")),
        llm_backend=backend,
        use_cache=_bool("USE_CACHE", g("USE_CACHE", "true")),
        self_consistency_runs=_pos_int("SELF_CONSISTENCY_RUNS", g("SELF_CONSISTENCY_RUNS", "3")),
        gemini_media_resolution=res,
        max_parallel_bills=_pos_int("MAX_PARALLEL_BILLS", g("MAX_PARALLEL_BILLS", "4")),
        log_level=g("LOG_LEVEL", "INFO").upper(),
        cache_dir=SOURCE_DIR / "cache" / "llm",
        logs_dir=SOURCE_DIR / "logs",
        prompts_dir=SOURCE_DIR / "prompts",
        templates_dir=REPO_ROOT / "test" / "csv",
        bills_dir=REPO_ROOT / "test" / "bills",
        output_dir=REPO_ROOT / "output",
        fixtures_dir=SOURCE_DIR / "tests" / "fixtures" / "llm",
        _keys={p: g(v, "").strip() for p, v in _KEY_VARS.items()
               if g(v, "").strip() and not g(v, "").startswith("your-")},
    )
