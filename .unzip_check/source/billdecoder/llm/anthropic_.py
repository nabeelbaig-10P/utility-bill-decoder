"""Anthropic adapter. Images as base64 blocks, JSON-schema structured output, highest working effort."""
from __future__ import annotations

import base64
import json

from billdecoder.config import ModelSpec
from billdecoder.errors import MissingApiKey, ModelError, ModelTimeout, RateLimited
from billdecoder.llm.base import ProviderResult


class AnthropicAdapter:
    def __init__(self, api_key: str, timeout_s: int = 600) -> None:
        import anthropic
        self._a = anthropic
        self._client = anthropic.Anthropic(api_key=api_key, timeout=timeout_s, max_retries=0)

    def call(self, *, task, prompt, images, json_schema, spec: ModelSpec, run_index, params) -> ProviderResult:
        a = self._a
        content = [{"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                                "data": base64.b64encode(img).decode()}} for img in images]
        content.append({"type": "text", "text": prompt})
        output_config: dict = {}
        if json_schema is not None:
            output_config["format"] = {"type": "json_schema", "schema": json_schema}
        if params.get("effort"):
            output_config["effort"] = params["effort"]
        kwargs: dict = dict(model=spec.model, max_tokens=int(params.get("max_tokens", 16000)),
                            messages=[{"role": "user", "content": content}])
        if output_config:
            kwargs["output_config"] = output_config
        if "temperature" in params:
            kwargs["temperature"] = params["temperature"]
        try:
            with self._client.messages.stream(**kwargs) as stream:
                msg = stream.get_final_message()
        except a.RateLimitError as e:
            raise RateLimited(f"Anthropic 429: {e}") from e
        except a.APITimeoutError as e:
            raise ModelTimeout(f"Anthropic timeout: {e}") from e
        except a.AuthenticationError as e:
            raise MissingApiKey(f"Anthropic auth error: {e}") from e
        except a.APIStatusError as e:
            err = ModelError(f"Anthropic error {e.status_code}: {e}")
            err.retryable = e.status_code >= 500 or e.status_code in (408, 409, 529)
            raise err from e
        except a.APIConnectionError as e:
            raise ModelError(f"Anthropic connection error: {e}") from e
        text = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
        if not text:
            raise ModelError(f"Anthropic returned no text (stop_reason={msg.stop_reason})")
        try:
            data = json.loads(text) if json_schema is not None else {"text": text}
        except json.JSONDecodeError as e:
            raise ModelError(f"Anthropic returned invalid JSON (stop_reason={msg.stop_reason}): {text[:200]}") from e
        return ProviderResult(data=data, usage={"input_tokens": msg.usage.input_tokens,
                                                "output_tokens": msg.usage.output_tokens})
