import asyncio
import copy
import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

from app.extraction.models import ExtractionError
from app.extraction.providers import ChatBackend, Completion
from app.extraction.service import ExtractionService
from app.schemas import SourceDocument
from app.storage.sqlite import SQLiteStore
from tests.extraction_fakes import ScriptedBackend, source_text
from tests.test_schemas import demo


class ExtractionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.store = SQLiteStore(Path(self.folder.name) / "test.sqlite3")
        self.source = SourceDocument(id="src_test", text=source_text(demo()["reference"]), origin="synthetic", url=None,
                                     received_at="2026-11-26T00:00:00+07:00")

    async def test_port_pending_fields_and_cache_never_reviewer_authority(self):
        backend = ScriptedBackend()
        provider = ExtractionService(backend, self.store)
        receipt = await provider.extract_with_receipt(self.source)
        self.assertFalse(receipt.model_result)
        self.assertEqual(receipt.calls[0].status, "success")
        self.assertTrue(all(f.reviewer_decision == "pending" and f.assumption is None for f in receipt.draft.fields))
        cached = await provider.extract_with_receipt(self.source)
        self.assertTrue(cached.cache_hit)
        self.assertEqual(cached.calls, [])
        self.assertEqual(len(backend.prompts), 1)
        self.assertEqual(await provider.extract(self.source), receipt.draft)
        source_part = json.loads(backend.prompts[0][1]["content"])["source"]
        self.assertEqual(set(source_part), {"id", "text", "origin"})
        self.assertNotIn("reference", source_part)
        self.assertNotIn("expected", source_part)
        self.assertNotIn("labels", source_part)

    async def test_missing_preserves_unknown_not_zero(self):
        def missing(data, count):
            data["fields"] = [f for f in data["fields"] if f["path"] != "min_amount_vnd"]
            return data
        receipt = await ExtractionService(ScriptedBackend(missing), self.store).extract_with_receipt(self.source)
        field = next(f for f in receipt.draft.fields if f.path == "min_amount_vnd")
        self.assertIsNone(field.value)
        self.assertEqual(field.semantic_status, "not_stated")
        self.assertTrue(receipt.draft.unresolved)

    async def test_bad_quote_repaired_once_with_recorded_test_double_usage(self):
        def bad_first(data, count):
            if count == 1:
                data["fields"][0]["evidence"][0]["quote"] = "invented quote"
            return data
        backend = ScriptedBackend(bad_first)
        receipt = await ExtractionService(backend, self.store).extract_with_receipt(self.source)
        self.assertEqual(len(receipt.calls), 2)
        self.assertEqual(receipt.calls[0].status, "invalid_evidence_locator")
        self.assertEqual(receipt.calls[1].status, "success")
        self.assertIn("repair_validation_codes", json.loads(backend.prompts[1][1]["content"]))
        self.assertEqual(self.store.budget()["calls"], 2)

    async def test_evidence_wrong_source_bounds_and_schema_are_rejected(self):
        def invalid_source(data, count):
            data["fields"][0]["evidence"][0]["source_id"] = "other_source"
            return data
        def invalid_bounds(data, count):
            last = data["fields"][-1]["evidence"][0]
            last["end"] += 100
            return data
        def self_approve(data, count):
            data["approved"] = True
            return data
        def bool_money(data, count):
            next(f for f in data["fields"] if f["path"] == "min_amount_vnd")["value"] = False
            return data
        for transform in (invalid_source, invalid_bounds, self_approve, bool_money):
            with self.subTest(transform=transform.__name__):
                backend = ScriptedBackend(transform)
                with self.assertRaises(ExtractionError) as caught:
                    await ExtractionService(backend, self.store).extract(self.source)
                self.assertEqual(len(caught.exception.calls), 2)
                self.assertEqual(len(backend.prompts), 2)

    async def test_first_service_predicate_is_distinct_and_synthetic_flag_rejected_on_public(self):
        spec = demo()["reference"] | {"required_flags": [{"key": "first_google_play_purchase",
                 "description": "First Google Play purchase", "scope": "Google Play only, not new MoMo customer"}]}
        source = SourceDocument.model_validate(self.source.model_dump() | {"text": source_text(spec), "origin": "public"})
        result = await ExtractionService(ScriptedBackend(), self.store).extract(source)
        flags = next(f.value for f in result.fields if f.path == "required_flags")
        self.assertEqual(flags[0]["key"], "first_google_play_purchase")
        spec["required_flags"][0]["key"] = "synthetic_customer_is_new"
        source = SourceDocument.model_validate(source.model_dump() | {"text": source_text(spec)})
        with self.assertRaises(ExtractionError) as caught:
            await ExtractionService(ScriptedBackend(), self.store).extract(source)
        self.assertEqual(caught.exception.code, "synthetic_audience_predicate_in_real_source")

    async def test_provider_errors_retry_bounded_and_timeout(self):
        backend = ScriptedBackend(failures=[ExtractionError("provider_unavailable", retryable=True)] * 3)
        with self.assertRaises(ExtractionError) as caught:
            await ExtractionService(backend, self.store).extract(self.source)
        self.assertEqual(len(caught.exception.calls), 2)
        backend = ScriptedBackend(failures=[ExtractionError("provider_http_401")])
        with self.assertRaises(ExtractionError) as caught:
            await ExtractionService(backend, self.store).extract(self.source)
        self.assertEqual(len(caught.exception.calls), 1)
        class Slow(ScriptedBackend):
            async def complete(self, *args, **kwargs):
                await asyncio.sleep(1)
        with self.assertRaises(ExtractionError) as caught:
            await ExtractionService(Slow(), self.store, timeout_s=.005).extract(self.source)
        self.assertEqual(caught.exception.code, "provider_timeout")
        self.assertEqual(len(caught.exception.calls), 2)

    async def test_budget_reservation_survives_restart_and_timeout_unknown_usage(self):
        call = self.store.reserve(provider="test_double", model="cost-test", model_result=False,
                                  prompt_hash="hash", maximum_microusd=4_999_999)
        restarted = SQLiteStore(self.store.path)
        with self.assertRaises(ExtractionError):
            await ExtractionService(ScriptedBackend(paid=True), restarted).extract(self.source)
        self.assertEqual(restarted.budget()["charged_or_reserved_microusd"], 4_999_999)
        restarted.settle(call, status="usage_known", latency_ms=1, input_tokens=1, output_tokens=0, actual_microusd=1)
        failed = ScriptedBackend(paid=True, failures=[ExtractionError("provider_timeout", retryable=True)] * 2)
        with self.assertRaises(ExtractionError) as caught:
            await ExtractionService(failed, restarted).extract(self.source)
        self.assertTrue(all(not c.usage_known and c.charge_microusd > 0 for c in caught.exception.calls))
        self.assertGreater(restarted.budget()["charged_or_reserved_microusd"], 1)

    async def test_http_adapters_wire_usage_refusal_and_no_secret_in_fingerprint(self):
        def handle(request):
            payload = json.loads(request.content)
            self.assertEqual(payload["messages"][0]["role"], "system")
            if request.url.path == "/api/chat":
                self.assertEqual(payload["format"], "json")
                return httpx.Response(200, json={"done": True, "done_reason": "stop", "message": {"content": "{}"},
                                                 "prompt_eval_count": 10, "eval_count": 20})
            self.assertEqual(payload["response_format"], {"type": "json_object"})
            return httpx.Response(200, json={"choices": [{"finish_reason": "stop", "message": {"content": "{}"}}],
                                            "usage": {"prompt_tokens": 10, "completion_tokens": 20}})
        transport = httpx.MockTransport(handle)
        ollama = ChatBackend(provider="ollama", model="model-local", base_url="http://localhost:11434", transport=transport)
        api = ChatBackend(provider="openai", model="model-api", base_url="https://api.openai.com/v1", api_key="fake-test-key",
                          input_rate="0.15", output_rate="0.60", transport=transport)
        for backend in (ollama, api):
            result = await backend.complete([{"role": "system", "content": "JSON"}], max_output_tokens=100, timeout_s=1)
            self.assertEqual((result.input_tokens, result.output_tokens), (10, 20))
            self.assertNotIn("fake-test-key", json.dumps(backend.fingerprint()))
        self.assertEqual(api.price(10, 20), 14)
        with self.assertRaises(ValueError):
            ChatBackend(provider="openai", model="model-api", base_url="https://api.openai.com/v1", api_key="fake-test-key",
                        input_rate="invalid-price", output_rate="0.60")

    async def test_ambiguous_external_and_unsupported_stay_explicit(self):
        def unclear(data, count):
            field = next(f for f in data["fields"] if f["path"] == "min_amount_vnd")
            field.update(value=None, semantic_status="ambiguous")
            next(f for f in data["fields"] if f["path"] == "required_flags").update(value=None, semantic_status="external_dependency")
            data["unsupported"] = ["Stacking order outside flat DSL"]
            return data
        result = await ExtractionService(ScriptedBackend(unclear), self.store).extract(self.source)
        self.assertEqual(result.unsupported, ["Stacking order outside flat DSL"])
        fields = {f.path: f for f in result.fields}
        self.assertEqual(fields["min_amount_vnd"].semantic_status, "ambiguous")
        self.assertIsNone(fields["min_amount_vnd"].value)
        self.assertEqual(fields["required_flags"].semantic_status, "external_dependency")

    async def test_cache_changes_with_source_and_model(self):
        backend = ScriptedBackend()
        service = ExtractionService(backend, self.store)
        await service.extract(self.source)
        same_text_new_id = SourceDocument.model_validate(self.source.model_dump() | {"id": "src_another_project"})
        rebound = await service.extract_with_receipt(same_text_new_id)
        self.assertTrue(rebound.cache_hit)
        self.assertEqual(rebound.draft.source_id, same_text_new_id.id)
        self.assertTrue(all(e.source_id == same_text_new_id.id for f in rebound.draft.fields for e in f.evidence))
        changed = SourceDocument.model_validate(self.source.model_dump() | {"text": self.source.text + "\nExtra note."})
        self.assertFalse((await service.extract_with_receipt(changed)).cache_hit)
        backend.model = "other-test-double-model"
        self.assertFalse((await service.extract_with_receipt(changed)).cache_hit)
        self.assertEqual(len(backend.prompts), 3)

    async def test_refusal_truncation_and_http_failure_are_bounded_and_sanitized(self):
        for reason, message in (("stop", {"content": None, "refusal": "policy refusal"}), ("length", {"content": "{"})):
            backend = ChatBackend(provider="openai", model="mock-http-"+reason, base_url="https://api.openai.com/v1",
                api_key="fake-test-key", input_rate="0.15", output_rate="0.60",
                transport=httpx.MockTransport(lambda request: httpx.Response(200, json={
                    "choices": [{"finish_reason": reason, "message": message}],
                    "usage": {"prompt_tokens": 10, "completion_tokens": 20}})))
            with self.assertRaises(ExtractionError) as caught:
                await ExtractionService(backend, self.store).extract(self.source)
            self.assertEqual(len(caught.exception.calls), 1)
            self.assertTrue(caught.exception.calls[0].usage_known)
        backend = ChatBackend(provider="ollama", model="mock-http-error", base_url="http://localhost:11434",
                              transport=httpx.MockTransport(lambda request: httpx.Response(401, text="SECRET RESPONSE BODY")))
        with self.assertRaises(ExtractionError) as caught:
            await ExtractionService(backend, self.store).extract(self.source)
        self.assertEqual(caught.exception.code, "provider_http_401")
        self.assertNotIn("SECRET", str(caught.exception))

    async def test_concurrent_reservations_cannot_each_spend_the_same_budget(self):
        def reserve(_):
            try:
                self.store.reserve(provider="test_double", model="concurrent", model_result=False,
                                   prompt_hash="hash", maximum_microusd=3_000_000)
                return True
            except ExtractionError:
                return False
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(reserve, (1, 2)))
        self.assertEqual(sum(outcomes), 1)
        self.assertEqual(self.store.budget()["charged_or_reserved_microusd"], 3_000_000)


if __name__ == "__main__":
    unittest.main()
