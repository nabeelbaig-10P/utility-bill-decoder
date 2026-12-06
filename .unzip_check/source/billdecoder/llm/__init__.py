"""LLM layer. Use `build_client(settings)`; nothing else should import an SDK."""
from __future__ import annotations

from billdecoder.config import Settings
from billdecoder.errors import MissingApiKey
from billdecoder.llm.base import LLMClient, ProviderResult
from billdecoder.llm.cache import DiskCache
from billdecoder.llm.fake import FakeAdapter
from billdecoder.llm.trajectory import Trajectory

__all__ = ["LLMClient", "ProviderResult", "build_client"]


class _NoKey:
    def __init__(self, provider: str, var: str) -> None:
        self.provider, self.var = provider, var

    def call(self, **_):
        raise MissingApiKey(f"{self.var} is not set (provider {self.provider}). Add it to source/.env")


def build_client(settings: Settings, *, use_cache: bool | None = None) -> LLMClient:
    cache = DiskCache(settings.cache_dir)
    traj = Trajectory(settings.logs_dir / "trajectory.jsonl")
    if settings.llm_backend == "fake":
        fake = FakeAdapter(settings.fixtures_dir)
        adapters = {"google": fake, "anthropic": fake}
    else:
        adapters = {}
        if settings.has_key("google"):
            from billdecoder.llm.gemini import GeminiAdapter
            adapters["google"] = GeminiAdapter(settings.api_key("google"))
        else:
            adapters["google"] = _NoKey("google", "GOOGLE_API_KEY")
        if settings.has_key("anthropic"):
            from billdecoder.llm.anthropic_ import AnthropicAdapter
            adapters["anthropic"] = AnthropicAdapter(settings.api_key("anthropic"))
        else:
            adapters["anthropic"] = _NoKey("anthropic", "ANTHROPIC_API_KEY")
    return LLMClient(adapters=adapters, cache=cache, trajectory=traj,
                     use_cache=settings.use_cache if use_cache is None else use_cache,
                     default_params={"google": {"media_resolution": settings.gemini_media_resolution},
                                     "anthropic": {"effort": "high"}})
