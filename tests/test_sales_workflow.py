"""S0/S1 integrity and atomicity checks against disposable databases only."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from app.main import create_app
from app.sales.data_adapter import starter_bundle, legacy_workflow, record
from app.sales.importer import preview, commit, migrate
from app.sales.workflow import VERSION, Workflow, digest, validate_workflow
from app.storage.sqlite import SQLiteStore, ConflictError
from app.sales.service import SalesService


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)/"test.sqlite3"
        self.store = SQLiteStore(self.path)
        self.bundle = starter_bundle()
        self.service = SalesService(self.store)
        self.key, self.token = "fixture_import_key", "synthetic_secret_for_import_not_a_real_token"

    def import_it(self, bundle=None, **overrides):
        bundle = self.bundle if bundle is None else bundle
        return commit(self.store, bundle, name=overrides.get("name", "Demo test"),
                      import_key=self.key, token=self.token, preview_digest=preview(bundle).get("digest", "0"*64))

    def snapshot(self):
        with self.store.connect() as db:
            return [tuple(r) for r in db.execute("SELECT * FROM projects ORDER BY id")], [tuple(r) for r in db.execute("SELECT * FROM access_tokens ORDER BY project_id")]

    def test_dry_run_reads_only_allowlisted_inputs_and_does_not_touch_database(self):
        before = self.path.read_bytes()
        actual_read = Path.read_bytes
        names = []
        def read(path):
            names.append(str(path)); return actual_read(path)
        with patch.object(Path, "read_bytes", read):
            result = preview(starter_bundle())
        self.assertTrue(result["valid"], result)
        self.assertEqual(result["writes"], 0)
        self.assertEqual(before, self.path.read_bytes())
        self.assertFalse(any("labels" in p or "recipe" in p or "quote-cases" in p or "review-queue" in p or "events" in p for p in names))

    def test_import_preserves_existing_workspace_and_survives_reopen(self):
        original = self.service.create(name="Existing user workspace", demo=True)
        before = self.store.get(original["id"])
        result = self.import_it()
        self.assertTrue(result["created"])
        self.assertEqual(self.store.get(original["id"]), before)
        reopened = SQLiteStore(self.path)
        saved = reopened.get(result["workspace_id"])
        self.assertEqual(saved["workflow"], preview(self.bundle)["bundle"])
        self.assertTrue(reopened.authorized(saved["id"], self.token))
        self.assertEqual(saved["schema_version"], VERSION)
        self.assertEqual(saved["workflow"]["quotes"], [])

    def test_repeat_and_concurrent_imports_create_exactly_one_workspace(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: self.import_it(), range(4)))
        self.assertEqual(sum(r["created"] for r in results), 1)
        self.assertEqual(len({r["workspace_id"] for r in results}), 1)
        before = self.snapshot()
        self.assertTrue(self.import_it()["replayed"])
        self.assertEqual(before, self.snapshot())
        self.assertEqual(self.store.get(results[0]["workspace_id"])["version"], 1)

    def test_same_key_changed_payload_conflicts_and_retains_prior_data(self):
        self.import_it(); before = self.snapshot()
        with self.assertRaisesRegex(ConflictError, "import_key_payload_conflict"):
            self.import_it(name="Changed name")
        changed = deepcopy(self.bundle); changed["offers"][0]["stock"]["value"] = 7
        with self.assertRaises(ConflictError): self.import_it(changed)
        self.assertEqual(before, self.snapshot())

    def test_changed_preview_digest_is_rejected_before_write(self):
        with self.assertRaisesRegex(ConflictError, "preview_changed"):
            commit(self.store,self.bundle,name="Demo",import_key=self.key,token=self.token,preview_digest="0"*64)
        self.assertEqual(self.snapshot(), ([], []))

    def test_invalid_field_has_path_and_never_writes_partial_data(self):
        for invalid in (-1, True, 1.1, "100"):
            bundle = deepcopy(self.bundle); bundle["offers"][4]["price_vnd"]["value"] = invalid
            result = self.import_it(bundle)
            self.assertFalse(result["valid"])
            self.assertIn("offers.4.price_vnd.value", str(result["errors"]))
        self.assertEqual(self.snapshot(), ([], []))

    def test_database_failure_between_document_and_token_rolls_back(self):
        with self.store.connect() as db:
            db.execute("CREATE TRIGGER fail_import BEFORE INSERT ON access_tokens BEGIN SELECT RAISE(ABORT, 'injected_test_failure'); END")
        with self.assertRaises(sqlite3.IntegrityError): self.import_it()
        self.assertEqual(self.snapshot(), ([], []))
        with self.store.connect() as db: db.execute("DROP TRIGGER fail_import")
        self.assertTrue(self.import_it()["created"])

    def test_unknown_zero_false_and_pending_review_remain_distinct(self):
        result = self.import_it(); w = self.store.get(result["workspace_id"])["workflow"]
        self.assertIn(None, [o["price_vnd"]["value"] for o in w["offers"]])
        self.assertIn(0, [o["stock"]["value"] for o in w["offers"]])
        self.assertIn(None, [o["stock"]["value"] for o in w["offers"]])
        self.assertIs(w["shop"]["other_charges_vnd"]["value"], 0)
        self.assertIs(w["customers"][1]["can_contact"]["value"], False)
        self.assertIsNone(w["customers"][0]["can_contact"]["value"])
        public = next(f for f in w["facts"] if f["id"] == "ref_apple_20w")
        self.assertIs(public["attributes"]["cable_included"]["value"], False)
        self.assertEqual(public["review"]["status"], "pending")
        self.assertIsNone(public["review"]["reviewer"])
        self.assertFalse(any(o["product_id"].startswith("ref_") for o in w["offers"]))

    def test_bad_joins_sources_duplicates_and_layer_mixing_are_rejected(self):
        changes = [("offers", "product_id", "missing"), ("customers", "shop_id", "another_shop"),
                   ("conversations", "customer_id", "foreign_customer"), ("orders", "policy_id", "missing"),
                   ("offers", "origin", "public")]
        for group, field, bad in changes:
            bundle = deepcopy(self.bundle); bundle[group][0][field] = bad
            self.assertFalse(preview(bundle)["valid"], (group, field))
        bundle = deepcopy(self.bundle); bundle["facts"][0]["attributes"]["max_w"]["evidence"][0]["source_id"] = "apple_adapter20"
        self.assertFalse(preview(bundle)["valid"])
        bundle = deepcopy(self.bundle); bundle["offers"].append(deepcopy(bundle["offers"][0]))
        self.assertIn("duplicate_id", str(preview(bundle)["errors"]))
        bundle = deepcopy(self.bundle); bundle["offers"][0]["price_vnd"]["evidence"][0]["source_id"]="shipping"
        self.assertIn("source_not_declared_on_record",str(preview(bundle)["errors"]))

    def test_labels_are_rejected_at_root_and_inside_dynamic_attributes(self):
        for key in ("labels", "expected", "design_case", "required_actions"):
            bundle = deepcopy(self.bundle); bundle[key] = []
            self.assertFalse(preview(bundle)["valid"])
            bundle = deepcopy(self.bundle); bundle["facts"][0]["attributes"][key] = deepcopy(bundle["facts"][0]["attributes"]["max_w"])
            self.assertIn("evaluation_only_field", str(preview(bundle)["errors"]))

    def test_review_approval_cannot_omit_real_reviewer_or_date(self):
        bundle = deepcopy(self.bundle); bundle["facts"][0]["review"] = {"status":"approved"}
        self.assertFalse(preview(bundle)["valid"])

    def linked_bundle(self):
        bundle=deepcopy(self.bundle);conv=bundle["conversations"][0]
        base=record("profile_1","shop_demo","conversations")
        span={"message_id":conv["messages"][0]["id"],"start":0,"end":4}
        bundle["profiles"]=[base|{"conversation_id":conv["id"],"customer_id":conv["customer_id"],"revision":1,
            "slots":{"budget_vnd":{"value":350000,"status":"known","constraint":"hard","evidence":[span]}}}]
        bundle["quotes"]=[record("quote_1","shop_demo","conversations")|{"conversation_id":conv["id"],
            "customer_id":conv["customer_id"],"profile_id":"profile_1","profile_revision":1,"version":1,
            "status":"needs_clarification","created_at":"2026-11-27T10:00:00+07:00","expires_at":"2026-11-27T10:10:00+07:00",
            "lines":[{"offer_id":"offer_charger_c20_a","offer_version":1,"quantity":1,"unit_price_vnd":220000}],
            "policy_ids":["tax_v1"],"promotion_id":None,"subtotal_vnd":220000,"shipping_vnd":None,
            "discount_vnd":0,"payable_vnd":None,"reasons":["shipping_unknown"]}]
        bundle["cases"]=[record("case_1","shop_demo","conversations")|{"customer_id":conv["customer_id"],
            "conversation_id":conv["id"],"order_id":None,"policy_ids":["tax_v1"],"status":"new","owner":None,
            "issue":"Need source","next_action":"Ask shop","unknowns":["shipping"],"evidence":[span]}]
        bundle["tasks"]=[record("task_1","shop_demo","conversations")|{"customer_id":conv["customer_id"],
            "conversation_id":conv["id"],"case_id":"case_1","status":"proposed","title":"Check fee",
            "owner":None,"due_at":None,"due_window":"Chiều mai","timezone":"Asia/Saigon","internal_only":True,"evidence":[span]}]
        return bundle

    def test_profile_quote_case_task_graph_and_customer_evidence_boundaries(self):
        bundle=self.linked_bundle()
        _,errors=validate_workflow(bundle);self.assertEqual(errors,[])
        self.assertIn("derived_records_require_service",str(preview(bundle)["errors"]))
        for group,field,bad in (("quotes","profile_revision",2),("cases","customer_id","customer_demo_2"),
                                ("tasks","case_id","missing_case"),("tasks","conversation_id",self.bundle["conversations"][1]["id"])):
            bad_bundle=deepcopy(bundle);bad_bundle[group][0][field]=bad
            _,errors=validate_workflow(bad_bundle);self.assertTrue(errors,(group,field))
        bad_bundle=deepcopy(bundle);bad_bundle["conversations"][0]["messages"][0]["sender"]="customer"
        _,errors=validate_workflow(bad_bundle);self.assertTrue(errors)
        bad_bundle=deepcopy(bundle);bad_bundle["conversations"][0]["messages"][0]["role"]="assistant_draft"
        _,errors=validate_workflow(bad_bundle);self.assertIn("draft_is_not_customer_fact",str(errors))
        bad_bundle=deepcopy(bundle);bad_bundle["tasks"][0]["evidence"][0]["end"]=99999
        _,errors=validate_workflow(bad_bundle);self.assertIn("invalid_message_span",str(errors))

    def test_confirmed_task_requires_staff_source_owner_due_and_confirmation(self):
        bundle=self.linked_bundle();task=bundle["tasks"][0];task["status"]="confirmed"
        _,errors=validate_workflow(bundle);self.assertTrue(errors)
        task.update(owner="Staff test",due_at="2026-11-28T15:00:00+07:00",confirmed_by="Staff test",confirmed_at="2026-11-27T10:00:00+07:00")
        _,errors=validate_workflow(bundle);self.assertIn("confirmed_task_requires_staff_evidence",str(errors))
        bundle["conversations"][0]["messages"][0]["role"]="staff"
        _,errors=validate_workflow(bundle);self.assertEqual(errors,[])

    def test_old_workspace_reads_without_writes_and_migrates_with_verbatim_backup(self):
        original = self.service.create(name="Old workspace", demo=True)
        token = original.pop("workspace_token")
        stored = self.store.get(original["id"]); before = self.snapshot()
        adapted, errors = validate_workflow(legacy_workflow(stored))
        self.assertEqual(errors, [])
        self.assertIsNone(adapted["shop"]["prices_include_tax"]["value"])
        self.assertEqual(before, self.snapshot())
        result = migrate(self.store, stored, expected_version=stored["version"])
        self.assertTrue(result["migrated"])
        self.assertTrue(self.store.authorized(stored["id"], token))
        with self.store.connect() as db:
            backup = db.execute("SELECT document,sha256 FROM sales_migration_backups").fetchone()
        self.assertEqual(json.loads(backup[0]), stored)
        self.assertEqual(backup[1], digest(stored))
        migrated = self.store.get(stored["id"])
        for key in ("products", "customers", "policies", "orders", "drafts", "followups"):
            self.assertEqual(migrated[key], stored[key])
        self.assertTrue(migrate(self.store,migrated,expected_version=migrated["version"])["already_current"])

    def test_migration_stale_or_failed_transaction_keeps_legacy_workspace(self):
        made = self.service.create(name="Old",demo=True); old = self.store.get(made["id"])
        with self.assertRaises(ConflictError): migrate(self.store, old, expected_version=99)
        with self.store.connect() as db:
            db.execute("CREATE TRIGGER fail_migration BEFORE UPDATE ON projects BEGIN SELECT RAISE(ABORT,'migration_failure'); END")
        with self.assertRaises(sqlite3.IntegrityError): migrate(self.store, old, expected_version=old["version"])
        self.assertEqual(self.store.get(old["id"]), old)
        with self.store.connect() as db:
            tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if "sales_migration_backups" in tables:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM sales_migration_backups").fetchone()[0], 0)

    def test_api_auth_export_preview_replay_and_no_legacy_order_bypass(self):
        with TestClient(create_app(store=self.store, provider=None)) as client:
            bad = client.post("/api/sales/imports/preview",json={"bundle":{"labels":[]}})
            self.assertEqual(bad.status_code,422)
            checked = client.post("/api/sales/imports/preview",json={"bundle":self.bundle}).json()
            self.assertTrue(checked["valid"])
            body = {"name":"HTTP demo","bundle":checked["bundle"],"preview_digest":checked["digest"]}
            headers = {"Authorization":"Bearer " + self.token}
            self.assertEqual(client.post("/api/sales/imports/test",json=body).status_code,422)
            result = client.post("/api/sales/imports/test",json=body,headers=headers).json()
            self.assertTrue(result["created"])
            self.assertTrue(client.post("/api/sales/imports/test",json=body,headers=headers).json()["replayed"])
            base = "/api/sales/" + result["workspace_id"]
            self.assertEqual(client.get(base+"/workflow").status_code,404)
            output = client.get(base+"/export",headers=headers).json()
            self.assertEqual(output["format"],VERSION)
            self.assertNotIn(self.token,json.dumps(output))
            reply = client.post(base+"/orders",headers=headers,json={"expected_version":1,
                "lines":[{"product_id":"charger_c20_a","quantity":1}]})
            self.assertEqual(reply.status_code,422)
            self.assertEqual(reply.json()["detail"]["code"],"workflow_requires_versioned_service")
            self.assertEqual(self.store.get(result["workspace_id"])["version"],1)


if __name__ == "__main__": unittest.main()
