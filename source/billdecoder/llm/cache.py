"""Content-addressed on-disk cache for LLM responses (committed so re-runs are identical)."""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any

from billdecoder import prompts
from billdecoder.config import ModelSpec


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def schema_hash(schema: dict | None) -> str:
    return sha256_hex(json.dumps(schema, sort_keys=True).encode())


def cache_key(*, task: str, prompt: str, image_hashes: list[str], schema: dict | None, spec: ModelSpec,
              run_index: int, params: dict | None) -> str:
    parts = [spec.provider, spec.model, prompts.PROMPT_VERSION, task, prompt, ",".join(image_hashes),
             schema_hash(schema), json.dumps(params or {}, sort_keys=True), str(run_index)]
    return sha256_hex("|".join(parts).encode())


class DiskCache:
    def __init__(self, root: Path) -> None:
        self.root = Path(root)

    def _path(self, key: str) -> Path:
        return self.root / key[:2] / f"{key}.json"

    def get(self, key: str) -> Any | None:
        p = self._path(key)
        if not p.is_file():
            return None
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None

    def put(self, key: str, value: Any) -> None:
        p = self._path(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=p.parent, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(value, f, ensure_ascii=False, sort_keys=True, indent=1)
            os.replace(tmp, p)
        except BaseException:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise
