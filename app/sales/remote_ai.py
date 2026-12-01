"""Explicit opt-in transport for the owner's free, authenticated ZeroGPU Space."""
import asyncio
import json
import os
import re

import httpx

from app.extraction.models import ExtractionError
from app.sales.consult_models import NeedProposal
from app.sales.local_ai import LocalCompletion

MODEL_REPO = "Qwen/Qwen3-4B"
MODEL_REVISION = "1cfa9a7208912126459214e8b04321603b3df60c"
API_VERSION = "momo-zero-gpu-1"


class ZeroGPUBackend:
    provider = "huggingface_zero_gpu"
    model = "qwen3:4b"
    model_result = True
    local_only = False
    timeout_s = 90

    def __init__(self, origin, service_token, *, transport=None):
        if not re.fullmatch(r"https://[a-z0-9-]+\.hf\.space", origin):
            raise ValueError("zerogpu_https_space_required")
        if not isinstance(service_token, str) or not 32 <= len(service_token) <= 200:
            raise ValueError("zerogpu_service_credential_required")
        self.origin, self.service_token, self.transport = origin, service_token, transport

    def fingerprint(self):
        return {"provider": self.provider, "model": self.model, "model_repo": MODEL_REPO,
                "model_revision": MODEL_REVISION, "transport": API_VERSION, "origin": self.origin,
                "model_result": True, "local_only": False, "quota_mode": "free_zero_gpu",
                "usage_method": "tokenized_visible_output", "input_rate": "0", "output_rate": "0"}

    def price(self, input_tokens, output_tokens):
        return 0

    def client(self):
        return httpx.AsyncClient(base_url=self.origin, trust_env=False, transport=self.transport,
                                 headers={"X-Momo-Service-Token": self.service_token},
                                 timeout=httpx.Timeout(90, connect=8))

    async def invoke(self, client, endpoint, data):
        response = await client.post("/gradio_api/call/" + endpoint, json={"data": data})
        if response.status_code == 429:
            raise ExtractionError("remote_model_quota")
        response.raise_for_status()
        event_id = response.json()["event_id"]
        if not isinstance(event_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", event_id):
            raise ValueError("invalid_gradio_event")
        size, event = 0, ""
        async with client.stream("GET", "/gradio_api/call/" + endpoint + "/" + event_id) as stream:
            stream.raise_for_status()
            async for line in stream.aiter_lines():
                size += len(line.encode())
                if size > 1_000_000:
                    raise ExtractionError("remote_model_response_too_large")
                if line.startswith("event:"):
                    event = line[6:].strip()
                elif line.startswith("data:") and event in {"complete", "error"}:
                    if event == "error":
                        raise ExtractionError("remote_model_failed")
                    value = json.loads(line[5:].strip())
                    if not isinstance(value, list) or len(value) != 1 or not isinstance(value[0], dict):
                        raise ValueError("invalid_gradio_result")
                    return value[0]
        raise ExtractionError("remote_model_incomplete")

    @staticmethod
    def check_metadata(value):
        if (value.get("model_repo") != MODEL_REPO or value.get("model_revision") != MODEL_REVISION or
                value.get("api_version") != API_VERSION or value.get("quota_mode") != "free_zero_gpu"):
            raise ExtractionError("remote_model_changed")

    async def status(self):
        result = {"configured": True, "provider": self.provider, "model": self.model,
                  "model_result": True, "local_only": False, "ready": False,
                  "quota_mode": "free_zero_gpu", "reason": "remote_model_unavailable"}
        try:
            async with asyncio.timeout(8), self.client() as client:
                metadata = await self.invoke(client, "metadata", [])
                self.check_metadata(metadata)
                result.update(ready=bool(metadata.get("ready")), reason=None,
                              model_revision=MODEL_REVISION)
        except ExtractionError as error:
            result["reason"] = error.code
        except (httpx.HTTPError, ValueError, KeyError, TypeError, TimeoutError):
            pass
        return result

    async def complete(self, messages, *, max_output_tokens, timeout_s, schema=None):
        if len(json.dumps(messages, ensure_ascii=False).encode()) + max_output_tokens + 512 > 8192:
            raise ExtractionError("local_context_too_large")
        if not 1 <= max_output_tokens <= 1024:
            raise ExtractionError("remote_output_limit")
        try:
            async with asyncio.timeout(min(timeout_s, 90)), self.client() as client:
                metadata = await self.invoke(client, "metadata", [])
                self.check_metadata(metadata)
                if not metadata.get("ready"):
                    raise ExtractionError("remote_model_unavailable")
                value = await self.invoke(client, "infer", [json.dumps(messages, ensure_ascii=False),
                    json.dumps(schema or NeedProposal.model_json_schema()), max_output_tokens])
                self.check_metadata(value)
                text = value["text"]
                counts = [value["input_tokens"], value["output_tokens"]]
                if not isinstance(text, str) or any(type(count) is not int or count < 0 for count in counts):
                    raise ValueError("invalid_model_usage")
                return LocalCompletion(text, *counts, value.get("status", "truncated"),
                                       generation_ms=max(0, int(value.get("generation_ms", 0))))
        except (httpx.TimeoutException, TimeoutError):
            raise ExtractionError("remote_model_timeout") from None
        except httpx.HTTPError:
            raise ExtractionError("remote_model_unavailable") from None
        except (ValueError, KeyError, TypeError):
            raise ExtractionError("remote_model_invalid_response") from None


def configured_remote_backend():
    origin = os.getenv("PROMOTION_SALES_REMOTE_URL", "")
    if not origin:
        return None
    if os.getenv("PROMOTION_SALES_AI_MODEL"):
        raise ValueError("choose_one_sales_ai_transport")
    return ZeroGPUBackend(origin, os.getenv("MOMO_SERVICE_TOKEN", ""))
