"""LLMClient: cache -> provider adapter (with retries) -> trajectory. No other module calls an SDK."""
from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Protocol

from tenacity import Retrying, retry_if_exception, stop_after_attempt, wait_exponential

from billdecoder import prompts
from billdecoder.config import ModelSpec
from billdecoder.errors import BillDecoderError
from billdecoder.llm.cache import DiskCache, cache_key
from billdecoder.llm.trajectory import Trajectory

MAX_ATTEMPTS = 4


@dataclass
class ProviderResult:
    data: dict
    usage: dict = field(default_factory=dict)


class ProviderAdapter(Protocol):
    def call(self, *, task: str, prompt: str, images: list[bytes], json_schema: dict | None,
             spec: ModelSpec, run_index: int, params: dict) -> ProviderResult: ...


def _retryable(exc: BaseException) -> bool:
    return isinstance(exc, BillDecoderError) and getattr(exc, "retryable", False)


class LLMClient:
    def __init__(self, *, adapters: dict[str, ProviderAdapter], cache: DiskCache, trajectory: Trajectory,
                 use_cache: bool = True, sleep: Callable[[float], None] = time.sleep,
                 default_params: dict[str, dict] | None = None) -> None:
        self.adapters = adapters
        self.cache = cache
        self.trajectory = trajectory
        self.use_cache = use_cache
        self._sleep = sleep
        self.default_params = default_params or {}

    def generate_json(self, *, task: str, prompt: str, images: list[bytes], json_schema: dict | None,
                      spec: ModelSpec, run_index: int = 0, params: dict | None = None,
                      prompt_files: list[str] | None = None) -> dict:
        params = {**self.default_params.get(spec.provider, {}), **(params or {})}
        hashes = [hashlib.sha256(i).hexdigest() for i in images]
        key = cache_key(task=task, prompt=prompt, image_hashes=hashes, schema=json_schema, spec=spec,
                        run_index=run_index, params=params)
        record: dict[str, Any] = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "task": task, "provider": spec.provider,
            "model": spec.model, "prompt_version": prompts.PROMPT_VERSION,
            "prompt_files": prompt_files or [], "image_sha256s": hashes, "run_index": run_index,
            "cache_key": key,
        }
        start = time.monotonic()
        if self.use_cache:
            hit = self.cache.get(key)
            if hit is not None:
                self.trajectory.write({**record, "response": hit, "usage": {}, "cache_hit": True,
                                       "latency_ms": int((time.monotonic() - start) * 1000), "error": None})
                return hit
        adapter = self.adapters.get(spec.provider)
        if adapter is None:
            raise BillDecoderError(f"No adapter configured for provider {spec.provider!r}")
        try:
            result = None
            for attempt in Retrying(stop=stop_after_attempt(MAX_ATTEMPTS), sleep=self._sleep,
                                    wait=wait_exponential(multiplier=1, max=20),
                                    retry=retry_if_exception(_retryable), reraise=True):
                with attempt:
                    result = adapter.call(task=task, prompt=prompt, images=images, json_schema=json_schema,
                                          spec=spec, run_index=run_index, params=params)
        except BaseException as e:
            self.trajectory.write({**record, "response": None, "usage": {}, "cache_hit": False,
                                   "latency_ms": int((time.monotonic() - start) * 1000),
                                   "error": f"{type(e).__name__}: {e}"})
            raise
        assert result is not None
        if self.use_cache:
            self.cache.put(key, result.data)
        self.trajectory.write({**record, "response": result.data, "usage": result.usage, "cache_hit": False,
                               "latency_ms": int((time.monotonic() - start) * 1000), "error": None})
        return result.data
