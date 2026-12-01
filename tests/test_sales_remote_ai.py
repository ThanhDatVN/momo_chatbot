import asyncio
import json
import os
import unittest
from unittest.mock import patch

import httpx

from app.extraction.models import ExtractionError
from app.sales.remote_ai import ZeroGPUBackend, configured_remote_backend, MODEL_REPO, MODEL_REVISION, API_VERSION


META = {"ready": True, "model_repo": MODEL_REPO, "model_revision": MODEL_REVISION,
        "api_version": API_VERSION, "quota_mode": "free_zero_gpu"}
SECRET = "synthetic_service_secret_for_test_only_12345"


class ZeroGPUTransportTests(unittest.TestCase):
    def backend(self, handler):
        return ZeroGPUBackend("https://owner-model.hf.space", SECRET, transport=httpx.MockTransport(handler))

    def test_structured_response_identity_and_secret_are_separate(self):
        seen = []
        def handler(request):
            seen.append(request)
            self.assertEqual(request.headers["X-Momo-Service-Token"], SECRET)
            if request.method == "POST":
                endpoint = request.url.path.rsplit("/", 1)[1]
                return httpx.Response(200, json={"event_id": endpoint})
            result = META if "/metadata/" in request.url.path else {
                **META, "text": '{"updates":[]}', "input_tokens": 35, "output_tokens": 6,
                "status": "complete", "generation_ms": 24}
            return httpx.Response(200, text="event: heartbeat\ndata: null\n\nevent: complete\ndata: " + json.dumps([result]) + "\n\n",
                                  headers={"Content-Type": "text/event-stream"})
        backend = self.backend(handler)
        self.assertTrue(asyncio.run(backend.status())["ready"])
        schema = {"type": "object", "properties": {"updates": {"type": "array"}}}
        result = asyncio.run(backend.complete([{"role": "user", "content": "Synthetic"}], schema=schema,
                                             max_output_tokens=100, timeout_s=3))
        self.assertEqual(result.text, '{"updates":[]}')
        self.assertEqual(result.output_tokens, 6)
        self.assertEqual(result.generation_ms, 24)
        infer = next(request for request in seen if request.method == "POST" and request.url.path.endswith("/infer"))
        self.assertEqual(json.loads(json.loads(infer.content)["data"][1]), schema)
        self.assertNotIn(SECRET, json.dumps(backend.fingerprint()))
        self.assertFalse(backend.local_only)
        self.assertEqual(backend.price(100, 100), 0)

    def test_revision_mismatch_blocks_inference(self):
        seen = []
        def handler(request):
            seen.append(request.url.path)
            if request.method == "POST":
                return httpx.Response(200, json={"event_id": "metadata"})
            return httpx.Response(200, text="event: complete\ndata: " + json.dumps([{**META, "model_revision": "other"}]) + "\n\n")
        backend = self.backend(handler)
        with self.assertRaisesRegex(ExtractionError, "remote_model_changed"):
            asyncio.run(backend.complete([], schema={}, max_output_tokens=100, timeout_s=3))
        self.assertFalse(any(path.endswith("/infer") for path in seen))

    def test_queue_quota_and_http_errors_are_safe_failures(self):
        backend = self.backend(lambda request: httpx.Response(429))
        self.assertEqual(asyncio.run(backend.status())["reason"], "remote_model_quota")
        with self.assertRaisesRegex(ExtractionError, "remote_model_quota"):
            asyncio.run(backend.complete([], schema={}, max_output_tokens=10, timeout_s=3))
        backend = self.backend(lambda request: httpx.Response(503))
        self.assertEqual(asyncio.run(backend.status())["reason"], "remote_model_unavailable")

    def test_origin_and_explicit_configuration_guards(self):
        for origin in ("http://owner.hf.space", "https://other.example", "https://user:pass@owner.hf.space",
                       "https://owner.hf.space/path", "https://owner.hf.space?key=test"):
            with self.assertRaises(ValueError):
                ZeroGPUBackend(origin, SECRET)
        with patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(configured_remote_backend())
        with patch.dict(os.environ, {"PROMOTION_SALES_REMOTE_URL": "https://owner-model.hf.space",
                                    "PROMOTION_SALES_AI_MODEL": "qwen3:4b", "MOMO_SERVICE_TOKEN": SECRET}):
            with self.assertRaisesRegex(ValueError, "choose_one_sales_ai_transport"):
                configured_remote_backend()

    def test_oversized_context_makes_no_network_request(self):
        def handler(request):
            self.fail("oversized input reached network")
        with self.assertRaisesRegex(ExtractionError, "local_context_too_large"):
            asyncio.run(self.backend(handler).complete([{"role": "user", "content": "x" * 9000}],
                                                       max_output_tokens=100, timeout_s=3))


if __name__ == "__main__":
    unittest.main()
