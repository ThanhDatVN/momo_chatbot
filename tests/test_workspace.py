import copy
import json
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app
from app.services.bundles import replay_bundle
from app.storage.sqlite import SQLiteStore, ConflictError


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = SQLiteStore(Path(self.temp.name)/"workspace.sqlite3")
        self.client = TestClient(create_app(store=self.store, provider=None))
        self.addCleanup(self.client.close)

    def sample(self, name="fixed"):
        p = self.client.post(f"/api/samples/{name}/projects", json={}).json()
        self.token = p.pop("project_token")
        self.headers = {"Authorization": "Bearer "+self.token}
        self.base = "/api/projects/"+p["id"]
        return p

    def call(self, path, p, extra=None, method="post", status=200):
        response = getattr(self.client, method)(self.base+path, headers=self.headers,
            json={"expected_version": p["version"], **(extra or {})})
        self.assertEqual(response.status_code, status, response.text[:1000])
        return response.json()

    def approved(self, name="fixed"):
        p = self.sample(name)
        p = self.call("/draft/initialize", p, {"mode": "sample", "actor": "simulated-workspace-user"})
        fields = copy.deepcopy(p["draft"]["fields"])
        for f in fields:
            f["reviewer_decision"] = "confirmed"
        p = self.call("/draft", p, {"fields": fields, "actor": "simulated-workspace-user"}, "put")
        return self.call("/approve", p, {"reviewer": "simulated-workspace-user", "limitations": ["Curated synthetic fixture; not AI"],
                                          "acknowledged_unresolved": p["draft"]["unresolved"]})

    def verify_run(self, p, spec=None):
        if spec is None:
            spec = json.loads(p["candidate_input"])
        version = self.call("/candidates", p, {"spec": spec, "actor": "simulated-workspace-user"})
        return self.call("/runs", version["project"], {"candidate_id": version["candidate"]["id"]})

    def test_three_samples_export_replay_and_reload(self):
        for name, expected in (("fixed", "mismatch_found"), ("percentage", "mismatch_found"), ("missing", "inconclusive")):
            with self.subTest(sample=name):
                p = self.approved(name)
                reference = copy.deepcopy(p["references"][0])
                result = self.verify_run(p)
                self.assertEqual(result["report"]["status"], expected)
                exported = self.client.get(self.base+"/runs/"+result["run_id"]+"/export", headers=self.headers)
                self.assertEqual(exported.status_code, 200)
                bundle = exported.json()
                self.assertTrue(replay_bundle(bundle)["matched"])
                self.assertNotIn(self.token, exported.text)
                self.assertEqual(bundle["reference"], reference)
                self.assertNotEqual(bundle["reference"]["id"], bundle["candidate"]["id"])
                reopened = TestClient(create_app(store=SQLiteStore(self.store.path), provider=None))
                try:
                    restored = reopened.get(self.base, headers=self.headers).json()
                    self.assertEqual(restored["references"][0], reference)
                    self.assertEqual(len(restored["candidates"]), 1)
                    self.assertFalse(restored["runs"][0]["stale"])
                finally:
                    reopened.close()

    def test_candidate_repair_keeps_reference_and_versions_old_result(self):
        p = self.approved()
        first = self.verify_run(p)
        reference = copy.deepcopy(first["project"]["references"][0])
        second = self.verify_run(first["project"], reference["spec"])
        self.assertEqual(second["report"]["status"], "no_mismatch_found_in_scope")
        self.assertEqual(second["project"]["references"], [reference])
        self.assertEqual(len(second["project"]["candidates"]), 2)
        self.assertTrue(second["project"]["runs"][0]["stale"])
        self.assertFalse(second["project"]["runs"][1]["stale"])
        saved = self.store.get(p["id"])
        saved["candidates"][0]["spec"]["min_comparison"] = "gte"
        with self.assertRaises(ConflictError):
            self.store.put(p["id"], saved, expected_version=saved["version"])

    def test_source_change_keeps_old_export_but_blocks_new_run(self):
        result = self.verify_run(self.approved())
        p = result["project"]
        p = self.call("/source", p, {"text": p["sources"][-1]["text"]+"\nSửa nguồn.", "origin": "synthetic", "actor": "test-user"}, "put")
        self.assertTrue(p["runs"][0]["stale"])
        self.call("/runs", p, {"candidate_id": p["active_candidate_id"]}, status=409)
        bundle = self.client.get(self.base+"/runs/"+result["run_id"]+"/export", headers=self.headers).json()
        self.assertTrue(bundle["run"]["stale"])
        self.assertTrue(replay_bundle(bundle)["matched"])
        self.call("/draft/initialize", p, {"mode": "sample", "actor": "test-user"}, status=422)
        manual = self.call("/draft/initialize", p, {"mode": "manual", "actor": "test-user"})
        self.assertTrue(all(f["value"] is None and f["semantic_status"] == "not_stated" for f in manual["draft"]["fields"]))

    def test_invalid_candidate_draft_survives_error_and_restore(self):
        result = self.verify_run(self.approved())
        p = self.call("/candidate-draft", result["project"], {"text": "{invalid JSON draft", "actor": "test-user"}, "put")
        self.assertTrue(p["candidate_dirty"])
        self.assertTrue(p["runs"][0]["stale"])
        self.call("/runs", p, {"candidate_id": p["active_candidate_id"]}, status=409)
        self.call("/candidates", p, {"spec": {"min_amount_vnd": False}, "actor": "test-user"}, status=422)
        restored = self.client.get(self.base, headers=self.headers).json()
        self.assertEqual(restored["candidate_input"], "{invalid JSON draft")
        good = restored["references"][0]["spec"]
        fixed = self.verify_run(restored, good)
        self.assertEqual(fixed["report"]["status"], "no_mismatch_found_in_scope")

    def test_provider_failure_does_not_replace_curated_draft(self):
        p = self.sample()
        p = self.call("/draft/initialize", p, {"mode": "sample", "actor": "test-user"})
        snapshot = copy.deepcopy(p["draft"])
        self.call("/extract", p, status=503)
        current = self.client.get(self.base, headers=self.headers).json()
        self.assertEqual(current["draft"], snapshot)
        self.assertEqual(current["draft_origin"], "curated_sample")

    def test_quote_locations_use_unicode_code_points(self):
        p = self.client.post("/api/projects", json={"text": "💗 ưu đãi\nGiảm 10.000 đồng", "origin": "synthetic"}).json()
        headers = {"Authorization": "Bearer "+p["project_token"]}
        response = self.client.post("/api/projects/"+p["id"]+"/evidence/locate", headers=headers, json={"quote": "Giảm 10.000 đồng"})
        evidence = response.json()["matches"][0]
        self.assertEqual(evidence["start"], 9)
        self.assertEqual(p["sources"][-1]["text"][evidence["start"]:evidence["end"]], evidence["quote"])

    def test_workspace_assets_private_files_and_export_auth(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/assets/workspace.js").status_code, 200)
        samples = self.client.get("/api/samples").json()["samples"]
        self.assertEqual([s["id"] for s in samples], ["fixed", "percentage", "missing"])
        self.assertTrue(all(set(s) == {"id", "title", "text"} for s in samples))
        for path in ("/.runtime/promotion.sqlite3", "/examples/fixed.json", "/data/generated/v1/labels/train/references.jsonl", "/.env"):
            self.assertEqual(self.client.get(path).status_code, 404)
        result = self.verify_run(self.approved())
        self.assertEqual(self.client.get(self.base+"/runs/"+result["run_id"]+"/export").status_code, 404)

    def test_bundle_tampering_is_reported(self):
        result = self.verify_run(self.approved())
        bundle = self.client.get(self.base+"/runs/"+result["run_id"]+"/export", headers=self.headers).json()
        altered = copy.deepcopy(bundle)
        altered["candidate"]["spec"]["min_comparison"] = "gte"
        self.assertFalse(replay_bundle(altered)["matched"])


if __name__ == "__main__":
    unittest.main()
