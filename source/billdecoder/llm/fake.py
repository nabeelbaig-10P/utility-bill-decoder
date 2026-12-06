"""Fake backend: serves only from tests/fixtures/llm/<cache_key>.json. Never touches the network."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from billdecoder.errors import BillDecoderError
from billdecoder.llm.base import ProviderResult
from billdecoder.llm.cache import cache_key


class FakeBackendMiss(BillDecoderError):
    pass


class FakeAdapter:
    def __init__(self, fixtures_dir: Path) -> None:
        self.fixtures_dir = Path(fixtures_dir)

    def call(self, *, task, prompt, images, json_schema, spec, run_index, params) -> ProviderResult:
        key = cache_key(task=task, prompt=prompt, image_hashes=[hashlib.sha256(i).hexdigest() for i in images],
                        schema=json_schema, spec=spec, run_index=run_index, params=params)
        path = self.fixtures_dir / f"{key}.json"
        if not path.is_file():
            raise FakeBackendMiss(
                f"LLM_BACKEND=fake and no cached response or fixture for task={task!r} "
                f"model={spec} run_index={run_index} (key {key[:12]}). Record one with a live run.")
        return ProviderResult(data=json.loads(path.read_text(encoding="utf-8")), usage={})
