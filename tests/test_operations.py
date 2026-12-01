import json
from pathlib import Path
import tempfile
import unittest
import subprocess
import sys

from fastapi.testclient import TestClient

from app.main import create_app
from app.operations import backup_database
from app.storage.sqlite import SQLiteStore


class OperationsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)
        self.store = SQLiteStore(self.path/"original.sqlite3")

    def test_logs_and_unhandled_errors_never_echo_secrets(self):
        app = create_app(store=self.store,provider=None)
        secret = "unit_fixture_secret_not_a_real_key"
        @app.get("/test-unhandled")
        def boom(): raise RuntimeError(secret)
        with TestClient(app) as client, self.assertLogs("promotion.requests",level="INFO") as captured:
            response = client.get("/test-unhandled?token="+secret,headers={"Authorization":"Bearer "+secret})
        self.assertEqual(response.status_code,500)
        self.assertNotIn(secret,response.text+"\n".join(captured.output))
        self.assertEqual(response.json()["detail"]["code"],"internal_error")
        self.assertEqual(json.loads(captured.records[0].message)["route"],"/test-unhandled")
        self.assertEqual(len(response.headers["x-request-id"]),32)

    def test_ready_and_project_route_log_templates(self):
        with TestClient(create_app(store=self.store,provider=None)) as client:
            self.assertEqual(client.get("/ready").json()["status"],"ready")
            with self.assertLogs("promotion.requests",level="INFO") as captured:
                response = client.get("/api/projects/private-id?key=private-value")
            self.assertEqual(response.status_code,404)
            self.assertEqual(response.headers["cache-control"],"no-store")
            self.assertNotIn("private",str(captured.output))
            self.assertEqual(json.loads(captured.records[0].message)["route"],"/api/projects/{project_id}")

    def test_backup_restore_preserves_access_and_global_budget_and_never_overwrites(self):
        self.store.put("fixture",{"id":"fixture","references":[],"runs":[],"sources":[],"audit":[]},expected_version=0)
        self.store.set_token("fixture","test_only_token")
        self.store.reserve(provider="test_double",model="not_billed",model_result=False,prompt_hash="unit",maximum_microusd=5_000_000)
        backup = self.path/"backup.sqlite3"; restored = self.path/"restored.sqlite3"
        evidence = backup_database(self.store.path,backup)
        self.assertEqual(evidence["charged_or_reserved_microusd"],5_000_000)
        backup_database(backup,restored)
        reopened = SQLiteStore(restored)
        self.assertTrue(reopened.authorized("fixture","test_only_token"))
        self.assertEqual(reopened.get("fixture"),self.store.get("fixture"))
        self.assertEqual(reopened.budget(),self.store.budget())
        before = restored.read_bytes()
        with self.assertRaises(FileExistsError): backup_database(backup,restored)
        self.assertEqual(restored.read_bytes(),before)

    def test_restore_cli_blocks_paid_calls_until_billing_is_reconciled(self):
        result = subprocess.run([sys.executable,"-m","app.operations","restore","--source",str(self.store.path),
                                 "--destination",str(self.path/"guarded.sqlite3")],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertTrue(json.loads(result.stdout)["recovery_budget_hold"])
        reopened = SQLiteStore(self.path/"guarded.sqlite3")
        self.assertEqual(reopened.budget()["charged_or_reserved_microusd"],5_000_000)
        from app.extraction.models import ExtractionError
        with self.assertRaisesRegex(ExtractionError,"global_api_budget_exhausted"):
            reopened.reserve(provider="test_double",model="not_billed",model_result=False,prompt_hash="unit",maximum_microusd=1)


if __name__ == "__main__": unittest.main()
