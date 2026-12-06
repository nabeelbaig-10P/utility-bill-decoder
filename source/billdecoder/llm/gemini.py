"""Gemini adapter (google-genai). Structured JSON output, default temperature and thinking."""
from __future__ import annotations

import json

from billdecoder.config import ModelSpec
from billdecoder.errors import BillDecoderError, MissingApiKey, ModelError, ModelTimeout, RateLimited
from billdecoder.llm.base import ProviderResult

_RES = {"low": "MEDIA_RESOLUTION_LOW", "medium": "MEDIA_RESOLUTION_MEDIUM", "high": "MEDIA_RESOLUTION_HIGH"}


class GeminiAdapter:
    def __init__(self, api_key: str, timeout_s: int = 300) -> None:
        from google import genai
        from google.genai import types
        self._types = types
        self._client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=timeout_s * 1000))

    def call(self, *, task, prompt, images, json_schema, spec: ModelSpec, run_index, params) -> ProviderResult:
        from google.genai import errors as gerr
        t = self._types
        parts = [t.Part.from_bytes(data=img, mime_type="image/png") for img in images] + [t.Part.from_text(text=prompt)]
        cfg: dict = {}
        if json_schema is not None:
            cfg.update(response_mime_type="application/json", response_json_schema=json_schema)
        res = _RES.get(params.get("media_resolution", ""))
        if res:
            cfg["media_resolution"] = res
        if "temperature" in params:
            cfg["temperature"] = params["temperature"]
        try:
            resp = self._client.models.generate_content(
                model=spec.model, contents=[t.Content(role="user", parts=parts)],
                config=t.GenerateContentConfig(**cfg))
        except gerr.APIError as e:
            code = getattr(e, "code", 0) or 0
            if code == 429:
                raise RateLimited(f"Gemini 429: {e}") from e
            if code in (401, 403):
                raise MissingApiKey(f"Gemini auth error {code}: {e}") from e
            err = ModelError(f"Gemini error {code}: {e}")
            err.retryable = code >= 500 or code in (408, 409)
            raise err from e
        except Exception as e:  # network / timeout
            if "timeout" in type(e).__name__.lower() or "timed out" in str(e).lower():
                raise ModelTimeout(f"Gemini timeout: {e}") from e
            raise ModelError(f"Gemini call failed: {type(e).__name__}: {e}") from e
        text = resp.text
        if not text:
            raise ModelError("Gemini returned no text (blocked or empty)")
        try:
            data = json.loads(text) if json_schema is not None else {"text": text}
        except json.JSONDecodeError as e:
            raise ModelError(f"Gemini returned invalid JSON: {text[:200]}") from e
        u = resp.usage_metadata
        usage = {"input_tokens": getattr(u, "prompt_token_count", None),
                 "output_tokens": getattr(u, "candidates_token_count", None),
                 "thinking_tokens": getattr(u, "thoughts_token_count", None)} if u else {}
        return ProviderResult(data=data, usage=usage)
