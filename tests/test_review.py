import copy
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app
from app.extraction.service import ExtractionService
from app.extraction.models import ExtractionError
from app.services.projects import ProjectService
from app.storage.sqlite import SQLiteStore, ConflictError
from app.verification import replay_report
from tests.extraction_fakes import ScriptedBackend, source_text
from tests.test_schemas import demo


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.store = SQLiteStore(Path(self.folder.name) / "test.sqlite3")
        self.backend = ScriptedBackend()
        self.provider = ExtractionService(self.backend, self.store)
        self.client = TestClient(create_app(store=self.store, provider=self.provider))
        self.addCleanup(self.client.close)
        self.spec = demo()["reference"]

    def create(self, text=None):
        project = self.client.post("/api/projects", json={"text": text or source_text(self.spec), "origin": "synthetic"}).json()
        self.base = "/api/projects/" + project["id"]
        self.headers = {"Authorization": "Bearer " + project.pop("project_token")}
        return project

    def call(self, path, body, method="post", expected=200):
        response = getattr(self.client, method)(self.base + path, json=body, headers=self.headers)
        self.assertEqual(response.status_code, expected, response.text[:1000])
        return response.json()

    def extract(self, project):
        return self.call("/extract", {"expected_version": project["version"]})

    def confirm(self, project, changes=None):
        fields = copy.deepcopy(project["draft"]["fields"])
        for field in fields:
            field["reviewer_decision"] = "confirmed"
            if changes and field["path"] in changes:
                field.update(changes[field["path"]])
        return self.call("/draft", {"expected_version": project["version"], "actor": "simulated-user-test-double", "fields": fields}, "put")

    def approve(self, project, **kwargs):
        return self.call("/approve", {"expected_version": project["version"], "reviewer": "simulated-user-test-double",
                                       "limitations": ["Synthetic integration fixture, no real human business review"], **kwargs})

    def test_complete_workflow_immutable_reference_run_restart_and_stale_source(self):
        project = self.extract(self.create())
        self.assertIsNone(project["active_reference_id"])
        self.call("/approve", {"expected_version": project["version"], "reviewer": "test-user", "limitations": []}, expected=422)
        project = self.approve(self.confirm(project))
        approved = copy.deepcopy(project["references"][0])
        result = self.call("/runs", {"expected_version": project["version"], "candidate": demo()["candidate"]})
        self.assertEqual(result["report"]["status"], "mismatch_found")
        self.assertEqual(result["report"]["scope"]["mode"], "approved_scoped")
        self.assertTrue(replay_report(result["report"]).matched)
        project = result["project"]
        self.assertFalse(project["runs"][0]["stale"])
        restarted = ProjectService(SQLiteStore(self.store.path))
        self.assertEqual(restarted.view(project["id"])["references"][0], approved)
        project = self.call("/source", {"expected_version": project["version"], "text": source_text(self.spec) + "\nChanged source.",
                                        "origin": "synthetic", "actor": "test-user"}, "put")
        self.assertTrue(project["runs"][0]["stale"])
        self.assertEqual(project["references"][0], approved)
        self.assertIsNone(project["draft"])
        self.call("/runs", {"expected_version": project["version"], "candidate": self.spec}, expected=409)
        saved = self.client.get(self.base + "/runs/" + result["run_id"], headers=self.headers).json()
        self.assertTrue(saved["stale"])
        self.assertTrue(replay_report(saved["report"]).matched)

    def test_editing_even_same_value_invalidates_approval_and_old_runs(self):
        project = self.approve(self.confirm(self.extract(self.create())))
        result = self.call("/runs", {"expected_version": project["version"], "candidate": self.spec})
        project = self.confirm(result["project"])
        self.assertIsNone(project["active_reference_id"])
        self.assertTrue(project["runs"][0]["stale"])
        project = self.approve(project)
        self.assertEqual(len(project["references"]), 2)
        self.assertNotEqual(project["references"][0]["id"], project["references"][1]["id"])
        self.assertTrue(project["runs"][0]["stale"])

    def test_unknown_requires_explicit_assumption_and_note_acknowledgement(self):
        text = "\n".join(line for line in source_text(self.spec).splitlines() if not line.startswith("min_amount_vnd ="))
        project = self.confirm(self.extract(self.create(text)))
        self.call("/approve", {"expected_version": project["version"], "reviewer": "test-user", "limitations": []}, expected=422)
        project = self.confirm(project, {"min_amount_vnd": {"value": 0, "assumption": "Only in this synthetic scope: no minimum"}})
        self.call("/approve", {"expected_version": project["version"], "reviewer": "test-user", "limitations": ["Synthetic"]}, expected=422)
        project = self.approve(project, acknowledged_unresolved=project["draft"]["unresolved"])
        reference = project["references"][0]
        self.assertEqual(reference["spec"]["min_amount_vnd"], 0)
        self.assertIn("min_amount_vnd", reference["assumptions"])
        self.assertEqual(next(f for f in reference["field_reviews"] if f["path"] == "min_amount_vnd")["semantic_status"], "not_stated")

    def test_provider_failure_preserves_draft_and_authenticated_access_cas(self):
        project = self.extract(self.create())
        snapshot = copy.deepcopy(project["draft"])
        self.assertEqual(self.client.get(self.base).status_code, 404)
        self.assertEqual(self.client.get(self.base, headers={"Authorization": "Bearer wrong"}).status_code, 404)
        self.call("/extract", {"expected_version": project["version"]-1}, expected=409)
        # Force a cache miss by changing provider identity, not by changing the user's draft.
        self.backend.model = "failing-test-double"
        self.backend.failures = [ExtractionError("provider_unavailable", retryable=True)] * 2
        self.call("/extract", {"expected_version": project["version"]}, expected=503)
        current = self.client.get(self.base, headers=self.headers).json()
        self.assertEqual(current["draft"], snapshot)
        self.assertEqual(current["version"], project["version"])

    def test_store_enforces_immutable_reference_history(self):
        project = self.approve(self.confirm(self.extract(self.create())))
        tampered = self.store.get(project["id"])
        tampered["references"][0]["reviewer"] = "altered"
        with self.assertRaises(ConflictError):
            self.store.put(project["id"], tampered, expected_version=project["version"])

    def test_invalid_quote_in_user_edit_is_rejected(self):
        project = self.extract(self.create())
        fields = copy.deepcopy(project["draft"]["fields"])
        fields[0]["evidence"][0]["quote"] = "wrong quote"
        self.call("/draft", {"expected_version": project["version"], "actor": "test-user", "fields": fields}, "put", expected=422)
        self.assertEqual(self.client.get(self.base, headers=self.headers).json()["version"], project["version"])

    def test_rounding_unknown_approval_keeps_limitations_and_run_inconclusive(self):
        self.spec = demo("percentage")["reference"]
        text = "\n".join(line for line in source_text(self.spec).splitlines() if not line.startswith("rounding ="))
        project = self.confirm(self.extract(self.create(text)))
        project = self.approve(project, acknowledged_unresolved=project["draft"]["unresolved"])
        self.assertIsNone(project["references"][0]["spec"]["rounding"])
        run = self.call("/runs", {"expected_version": project["version"], "candidate": self.spec})
        self.assertEqual(run["report"]["status"], "inconclusive")
        self.assertGreater(run["report"]["coverage"]["excluded_required"], 0)

    def test_unsupported_and_external_dependency_block_even_confirmed_fields(self):
        for kind in ("unsupported", "external_dependency"):
            def transform(data, count):
                if kind == "unsupported":
                    data["unsupported"] = ["Stamp collection outside DSL"]
                else:
                    next(f for f in data["fields"] if f["path"] == "required_flags").update(
                        value=None, semantic_status="external_dependency")
                return data
            self.backend.model = "test-double-" + kind
            self.backend.transform = transform
            project = self.confirm(self.extract(self.create()))
            self.call("/approve", {"expected_version": project["version"], "reviewer": "test-user", "limitations": ["Synthetic"],
                                    "acknowledged_unresolved": project["draft"]["unresolved"]}, expected=422)

    def test_source_changed_during_extraction_cannot_overwrite_new_draft_state(self):
        project = self.create()
        original_complete = self.backend.complete
        async def change_during_call(*args, **kwargs):
            result = await original_complete(*args, **kwargs)
            self.client.app.state.projects.replace_source(project["id"], expected_version=project["version"],
                text=source_text(self.spec) + "\nConcurrent source revision.", origin="synthetic", actor="test-user")
            return result
        self.backend.complete = change_during_call
        self.call("/extract", {"expected_version": project["version"]}, expected=409)
        current = self.client.get(self.base, headers=self.headers).json()
        self.assertIsNone(current["draft"])
        self.assertTrue(current["sources"][-1]["text"].endswith("Concurrent source revision."))
        self.assertEqual(current["version"], project["version"]+1)


if __name__ == "__main__":
    unittest.main()
