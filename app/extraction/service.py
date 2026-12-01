"""Managed provider implements the existing ExtractionProvider.extract port."""
from __future__ import annotations

import asyncio
import json
import time

from pydantic import ValidationError

from app.schemas import ExtractionDraft, SourceDocument
from app.extraction.models import ExtractionError, ExtractionReceipt, PROMPT_VERSION
from app.extraction.prompt import messages
from app.extraction.validation import parse_proposal, validate_draft
from app.verification.models import content_hash


class ExtractionService:
    def __init__(self, backend, store, *, timeout_s=20, max_output_tokens=6000, retries=1):
        if not 0 < timeout_s <= 60 or type(max_output_tokens) is not int or not 1 <= max_output_tokens <= 8192 or retries not in (0, 1):
            raise ValueError("invalid extraction limits")
        self.backend, self.store = backend, store
        self.timeout_s, self.max_output_tokens, self.retries = timeout_s, max_output_tokens, retries

    async def extract(self, source: SourceDocument) -> ExtractionDraft:
        return (await self.extract_with_receipt(source)).draft

    async def extract_with_receipt(self, source: SourceDocument) -> ExtractionReceipt:
        source = SourceDocument.model_validate(source.model_dump())
        started = time.perf_counter_ns()
        backend = self.backend
        pricing = {key: str(value) for key, value in backend.fingerprint().items() if key in {"input_rate", "output_rate"}}
        if not backend.model_result:
            pricing["note"] = "Scripted test-double prices; not provider billing"
        calls = []
        # Cache text/model/prompt/schema, independently of a project's generated source ID.
        # IDs are locators, so cached evidence is rebound only after matching the text hash.
        canonical_source = SourceDocument.model_validate(source.model_dump() | {"id": "cache_source"})
        key = content_hash({"source_hash": source.content_hash(), "origin": source.origin,
                            "backend": backend.fingerprint(), "messages": messages(canonical_source),
                            "output_limit": self.max_output_tokens})
        cached = self.store.cached(key)
        if cached:
            cached["source_id"] = source.id
            for field in cached["fields"]:
                for evidence in field["evidence"]:
                    evidence["source_id"] = source.id
            draft = ExtractionDraft.model_validate(cached)
            validate_draft(draft, source)
            if any(f.reviewer_decision != "pending" or f.assumption is not None for f in draft.fields):
                raise ExtractionError("invalid_cached_review_authority")
            return ExtractionReceipt(draft=draft, provider=backend.provider, model=backend.model,
                                     model_result=backend.model_result, source_hash=source.content_hash(), cache_hit=True,
                                     latency_ms=(time.perf_counter_ns()-started)//1_000_000, calls=[], pricing=pricing)
        repair = None
        for attempt in range(self.retries + 1):
            prompt = messages(source, repair)
            encoded = json.dumps(prompt, ensure_ascii=False).encode("utf-8")
            # A conservative byte bound plus chat framing: never use a guessed average tokens/character.
            input_bound = len(encoded) + 1024
            reservation = backend.price(input_bound, self.max_output_tokens)
            try:
                call_id = self.store.reserve(provider=backend.provider, model=backend.model, model_result=backend.model_result,
                                              prompt_hash=content_hash(prompt), maximum_microusd=reservation)
            except ExtractionError as exc:
                raise ExtractionError(exc.code, calls=calls) from None
            call_start = time.perf_counter_ns()
            response = None
            code, retryable, draft = "success", False, None
            try:
                async with asyncio.timeout(self.timeout_s):
                    response = await backend.complete(prompt, max_output_tokens=self.max_output_tokens, timeout_s=self.timeout_s)
                if response.status != "complete":
                    raise ExtractionError("provider_" + response.status)
                draft = parse_proposal(response.text, source, model_version="model_" + content_hash(backend.fingerprint())[:20],
                                       prompt_version=PROMPT_VERSION)
            except (ValidationError, ExtractionError) as exc:
                code = exc.code if isinstance(exc, ExtractionError) else "invalid_model_schema"
                retryable = exc.retryable if isinstance(exc, ExtractionError) else True
                if response is not None and code not in {"provider_refusal", "provider_truncated"}:
                    retryable = True  # At most one schema/evidence repair, never recursive retries.
                repair = [code]
            except TimeoutError:
                code, retryable = "provider_timeout", True
            except asyncio.CancelledError:
                self.store.settle(call_id, status="cancelled_usage_unknown", latency_ms=(time.perf_counter_ns()-call_start)//1_000_000)
                raise
            except Exception:
                code = "provider_internal_error"
            known = response is not None and response.input_tokens is not None and response.output_tokens is not None
            cost = backend.price(response.input_tokens, response.output_tokens) if known else None
            if known and (response.input_tokens > input_bound or response.output_tokens > self.max_output_tokens or cost > reservation):
                code, retryable, draft = "provider_usage_exceeded_reservation", False, None
                cost = max(cost, reservation)
            record = self.store.settle(call_id, status=code, latency_ms=(time.perf_counter_ns()-call_start)//1_000_000,
                                       input_tokens=response.input_tokens if known else None,
                                       output_tokens=response.output_tokens if known else None, actual_microusd=cost)
            calls.append(record)
            if draft is not None and code == "success":
                self.store.cache(key, draft.model_dump(mode="json"))
                return ExtractionReceipt(draft=draft, provider=backend.provider, model=backend.model,
                                         model_result=backend.model_result, source_hash=source.content_hash(), cache_hit=False,
                                         latency_ms=(time.perf_counter_ns()-started)//1_000_000, calls=calls, pricing=pricing)
            if not retryable or attempt == self.retries:
                raise ExtractionError(code, retryable=retryable, calls=calls)
        raise AssertionError("unreachable")
