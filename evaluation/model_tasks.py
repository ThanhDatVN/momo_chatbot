"""Optional real provider runs. Shared backend/ledger, no fake provider fallback."""
import asyncio
import json
import time
from pathlib import Path

from app.extraction.models import ExtractionError
from app.extraction.providers import configured_backend
from app.extraction.service import ExtractionService
from app.schemas import SourceDocument
from app.storage.sqlite import SQLiteStore
from app.verification.models import content_hash
from evaluation.baselines import baseline_messages
from evaluation.common import rows, timestamp, write_rows


async def run_extraction(dataset, folder, *, limit=12, splits=("train",), db_path=".runtime/promotion.sqlite3"):
    backend = configured_backend()
    if backend.model_result is not True:
        raise ExtractionError("real_provider_required")
    store = SQLiteStore(db_path)
    provider = ExtractionService(backend, store)
    output = []
    for split in splits:
        for doc in rows(dataset/"inputs"/split/"documents.jsonl")[:limit]:
            source = SourceDocument(id=doc["id"], text=doc["text"], origin="synthetic", url=None, received_at=timestamp())
            try:
                receipt = await provider.extract_with_receipt(source)
                record = {"document_id": doc["id"], "split": split, "model_result": receipt.model_result,
                          "draft": receipt.draft.model_dump(mode="json"), "receipt": receipt.model_dump(mode="json")}
            except ExtractionError as exc:
                record = {"document_id": doc["id"], "split": split, "model_result": True, "error": exc.code,
                          "calls": [c.model_dump(mode="json") for c in exc.calls]}
            output.append(record)
    write_rows(Path(folder)/"model-extractions.jsonl", output)
    return output


async def run_free_reading(tasks, folder, *, db_path=".runtime/promotion.sqlite3", timeout_s=20, max_output_tokens=2000):
    backend = configured_backend()
    if backend.model_result is not True:
        raise ExtractionError("real_provider_required")
    store = SQLiteStore(db_path)
    observations = []
    for task in tasks:
        messages = baseline_messages(task)
        prompt_hash = content_hash(messages)
        cache_key = content_hash({"task_kind": "m5_free_reading_v1", "prompt_hash": prompt_hash,
                                  "backend": backend.fingerprint(), "output_limit": max_output_tokens})
        cached = store.cached(cache_key)
        if cached:
            observations.append(cached | {"cache_hit": True, "calls": []})
            continue
        call_ids = []
        observation = {"task_id": task["task_id"], "input_hash": task["input_hash"], "method": "llm_free_reading",
                       "model_result": True, "provider": backend.provider, "model": backend.model,
                       "provider_fingerprint":backend.fingerprint(),
                       "prompt_version": "m5-free-reading-0.1", "prompt_hash": prompt_hash, "cache_hit": False}
        for attempt in range(2):
            bound = len(json.dumps(messages, ensure_ascii=False).encode("utf-8"))+1024
            reservation = backend.price(bound, max_output_tokens)
            try:
                call_id = store.reserve(provider=backend.provider, model=backend.model, model_result=True,
                    prompt_hash=prompt_hash, maximum_microusd=reservation)
            except ExtractionError as exc:
                observation.update(error=exc.code, verdict=None, probe_id=None)
                break
            started = time.perf_counter_ns(); response = None; result = None; status = "success"; retry = False
            try:
                async with asyncio.timeout(timeout_s):
                    response = await backend.complete(messages, max_output_tokens=max_output_tokens, timeout_s=timeout_s)
                if response.status != "complete":
                    raise ExtractionError("provider_"+response.status)
                result = json.loads(response.text)
                if not isinstance(result,dict):
                    raise ValueError("object required")
                if result.get("verdict") not in {"mismatch", "no_mismatch", "inconclusive", "unsupported"}:
                    raise ValueError("invalid verdict")
                if result.get("probe_id") is not None and not isinstance(result["probe_id"], str):
                    raise ValueError("invalid probe ID")
            except (ValueError, TypeError):
                status, retry = "invalid_baseline_output", True
            except ExtractionError as exc:
                status, retry = exc.code, exc.retryable
            except TimeoutError:
                status, retry = "provider_timeout", True
            except asyncio.CancelledError:
                store.settle(call_id, status="cancelled_usage_unknown", latency_ms=(time.perf_counter_ns()-started)//1_000_000)
                raise
            except Exception:
                status = "provider_internal_error"
            known = response is not None and response.input_tokens is not None and response.output_tokens is not None
            cost = backend.price(response.input_tokens,response.output_tokens) if known else None
            if known and (response.input_tokens > bound or response.output_tokens > max_output_tokens or cost > reservation):
                status, retry, result = "provider_usage_exceeded_reservation", False, None
            record = store.settle(call_id, status=status, latency_ms=(time.perf_counter_ns()-started)//1_000_000,
                input_tokens=response.input_tokens if known else None, output_tokens=response.output_tokens if known else None,
                actual_microusd=cost)
            call_ids.append(record.model_dump(mode="json"))
            if status == "success":
                observation.pop("error",None)
                observation.update(verdict=result["verdict"], probe_id=result.get("probe_id"), reason=result.get("reason"))
                break
            observation.update(error=status, verdict=None, probe_id=None)
            if not retry or attempt:
                break
        observation["calls"] = call_ids
        observations.append(observation)
        if observation.get("verdict"):
            store.cache(cache_key, observation)
    write_rows(Path(folder)/"llm-free-reading.jsonl", observations)
    return observations
