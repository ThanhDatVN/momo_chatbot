"""HTTP transport adapters, separate from parsing/review. No provider keys in records."""
from __future__ import annotations

import json
import os
import shutil
import time
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_CEILING
from urllib.parse import urlparse

import httpx

from app.extraction.models import ExtractionError


@dataclass(frozen=True)
class Completion:
    text: str
    input_tokens: int | None
    output_tokens: int | None
    status: str = "complete"


class ChatBackend:
    def __init__(self, *, provider, model, base_url, input_rate="0", output_rate="0", api_key=None, transport=None):
        parsed = urlparse(base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("invalid provider URL")
        if provider == "openai" and parsed.scheme != "https":
            raise ValueError("OpenAI requires HTTPS")
        self.provider, self.model, self.base_url = provider, model, base_url.rstrip("/")
        self.model_result, self.api_key, self.transport = True, api_key, transport
        try:
            self.input_rate, self.output_rate = Decimal(input_rate), Decimal(output_rate)
        except (InvalidOperation, TypeError):
            raise ValueError("invalid provider prices") from None
        if any(not rate.is_finite() or rate < 0 or rate > 10000 for rate in (self.input_rate, self.output_rate)):
            raise ValueError("invalid provider prices")
        if provider == "openai" and (not api_key or self.input_rate <= 0 or self.output_rate <= 0):
            raise ValueError("OpenAI requires key and explicit verified positive token prices")

    def fingerprint(self):
        return {"provider": self.provider, "model": self.model, "base_url": self.base_url,
                "input_rate": str(self.input_rate), "output_rate": str(self.output_rate), "model_result": True}

    def price(self, input_tokens, output_tokens):
        # USD per million tokens -> integer micro-USD. No float currency arithmetic.
        return int((input_tokens * self.input_rate + output_tokens * self.output_rate).to_integral_value(rounding=ROUND_CEILING))

    async def complete(self, messages, *, max_output_tokens, timeout_s):
        if self.provider == "ollama":
            url = self.base_url + "/api/chat"
            payload = {"model": self.model, "messages": messages, "stream": False, "format": "json",
                       "options": {"temperature": 0, "num_predict": max_output_tokens}}
            headers = {}
        else:
            url = self.base_url + "/chat/completions"
            payload = {"model": self.model, "messages": messages, "stream": False,
                       "response_format": {"type": "json_object"}, "max_completion_tokens": max_output_tokens}
            headers = {"Authorization": "Bearer " + self.api_key}
        try:
            async with httpx.AsyncClient(timeout=timeout_s, trust_env=False, transport=self.transport) as client:
                async with client.stream("POST", url, json=payload, headers=headers) as response:
                    if response.status_code >= 400:
                        raise ExtractionError("provider_http_" + str(response.status_code),
                                              retryable=response.status_code == 429 or response.status_code >= 500)
                    raw = bytearray()
                    async for chunk in response.aiter_bytes():
                        raw.extend(chunk)
                        if len(raw) > 1_000_000:
                            raise ExtractionError("provider_response_too_large")
            data = json.loads(raw)
            if self.provider == "ollama":
                status = "complete" if data.get("done") and data.get("done_reason") != "length" else "truncated"
                result = Completion(data["message"]["content"], data.get("prompt_eval_count"), data.get("eval_count"), status)
            else:
                choice = data["choices"][0]
                message = choice["message"]
                status = "refusal" if message.get("refusal") else "complete" if choice["finish_reason"] == "stop" else "truncated"
                usage = data.get("usage", {})
                result = Completion(message.get("content") or "", usage.get("prompt_tokens"), usage.get("completion_tokens"), status)
            for value in (result.input_tokens, result.output_tokens):
                if value is not None and (type(value) is not int or value < 0):
                    raise ExtractionError("provider_invalid_usage")
            if not isinstance(result.text, str):
                raise ExtractionError("provider_invalid_content")
            return result
        except httpx.TimeoutException:
            raise ExtractionError("provider_timeout", retryable=True) from None
        except httpx.HTTPError:
            raise ExtractionError("provider_unavailable", retryable=True) from None
        except (KeyError, IndexError, ValueError, TypeError):
            raise ExtractionError("provider_invalid_response") from None


def configured_backend():
    provider = os.getenv("PROMOTION_PROVIDER", "ollama")
    if provider == "ollama":
        model = os.getenv("PROMOTION_OLLAMA_MODEL")
        if not model:
            raise ExtractionError("ollama_model_not_configured")
        return ChatBackend(provider="ollama", model=model, base_url=os.getenv("PROMOTION_OLLAMA_URL", "http://127.0.0.1:11434"))
    if provider == "openai":
        names = ("OPENAI_API_KEY", "PROMOTION_OPENAI_MODEL", "PROMOTION_INPUT_USD_PER_MILLION", "PROMOTION_OUTPUT_USD_PER_MILLION")
        if not all(os.getenv(name) for name in names):
            raise ExtractionError("openai_not_configured")
        return ChatBackend(provider="openai", model=os.environ[names[1]], base_url="https://api.openai.com/v1",
                           api_key=os.environ[names[0]], input_rate=os.environ[names[2]], output_rate=os.environ[names[3]])
    raise ExtractionError("unknown_provider")


async def probe_availability():
    result = {"ollama_cli_available": shutil.which("ollama") is not None,
              "openai_key_present": bool(os.getenv("OPENAI_API_KEY")),
              "openai_model_configured": bool(os.getenv("PROMOTION_OPENAI_MODEL")),
              "real_model_extraction_calls": 0, "api_charge_microusd": 0}
    started = time.perf_counter_ns()
    try:
        url = os.getenv("PROMOTION_OLLAMA_URL", "http://127.0.0.1:11434")
        parsed = urlparse(url)
        if parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.scheme not in {"http", "https"}:
            raise ValueError("invalid configured URL")
        async with httpx.AsyncClient(timeout=2, trust_env=False) as client:
            response = await client.get(url.rstrip("/") + "/api/tags")
            response.raise_for_status()
            result["ollama_models"] = [m["name"] for m in response.json()["models"]][:20]
        result["ollama_status"] = "reachable"
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
        result.update(ollama_status="unavailable", ollama_error_type=type(exc).__name__)
    result["ollama_probe_latency_ms"] = (time.perf_counter_ns() - started) // 1_000_000
    return result
