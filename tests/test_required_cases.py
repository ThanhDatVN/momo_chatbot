import copy
import json
import unittest

from fastapi.testclient import TestClient
from app.main import create_app
from app.storage.sqlite import SQLiteStore
from app.services.bundles import replay_bundle
from tests import test_workspace as workspace_test


class RequiredCaseTests(unittest.TestCase):
    setUp = workspace_test.WorkspaceTests.setUp
    sample = workspace_test.WorkspaceTests.sample
    call = workspace_test.WorkspaceTests.call
    approved = workspace_test.WorkspaceTests.approved
    verify_run = workspace_test.WorkspaceTests.verify_run

    def test_required_unknown_preserves_missing_zero_false_and_does_not_pass(self):
        p = self.approved()
        tx = {"currency":"VND","amount_vnd":0,"uses_before":0,"flags":{"known":False}}
        p = self.call("/required-cases",p,{"cases":[{"name":"Explicit unknown fixture","transaction":tx}],"actor":"automated_case_fixture"},"put")
        self.assertEqual(p["required_cases"][0]["transaction"],tx)
        self.assertEqual(p["case_suite_revision"],1)
        # No known false conditions on amount=20000; missing time/funding/channel remains unknown.
        tx["amount_vnd"]=20000
        p = self.call("/required-cases",p,{"cases":[{"name":"Required unknown fixture","transaction":tx}],"actor":"automated_case_fixture"},"put")
        result = self.verify_run(p,p["references"][0]["spec"])
        self.assertEqual(result["report"]["status"],"inconclusive")
        self.assertEqual(result["report"]["plan"]["additional_required"],[tx])
        pinned = next(p for p in result["report"]["plan"]["probes"] if p["transaction"] == tx)
        self.assertEqual(pinned["group"],"required")
        evaluated = next(c for c in result["report"]["cases"] if c["probe_id"] == pinned["id"])
        self.assertEqual(evaluated["reference"]["decision"],"indeterminate")

    def test_suite_changes_make_old_report_stale_and_snapshots_survive_reload(self):
        first = self.verify_run(self.approved())
        p = first["project"]; ref_id=p["active_reference_id"]
        witness = next(v["transaction"] for v in first["report"]["plan"]["probes"] if v["id"] in first["report"]["witness_ids"])
        p = self.call("/required-cases",p,{"cases":[{"name":"Pinned fixture witness","transaction":witness}],"actor":"automated_case_fixture"},"put")
        self.assertEqual(p["active_reference_id"],ref_id)
        self.assertTrue(p["runs"][0]["stale"])
        exported = self.client.get(self.base+"/runs/"+first["run_id"]+"/export",headers=self.headers).json()
        self.assertEqual(exported["run"]["required_cases"],[])
        self.assertTrue(replay_bundle(exported)["matched"])
        with TestClient(create_app(store=SQLiteStore(self.store.path),provider=None)) as reloaded:
            self.assertEqual(reloaded.get(self.base,headers=self.headers).json()["required_cases"],p["required_cases"])
        result = self.verify_run(p,p["references"][0]["spec"])
        self.assertEqual(result["report"]["status"],"no_mismatch_found_in_scope")
        fresh = self.client.get(self.base+"/runs/"+result["run_id"]+"/export",headers=self.headers).json()
        self.assertEqual(fresh["run"]["required_cases"],p["required_cases"])
        self.assertTrue(replay_bundle(fresh)["matched"])
        self.assertFalse(result["project"]["runs"][-1]["stale"])

    def test_invalid_duplicates_limit_auth_and_conflicts_do_not_mutate_cases(self):
        p = self.sample()
        def edit(cases,**extra):
            return self.client.put(self.base+"/required-cases",headers=self.headers,json={"expected_version":p["version"],"actor":"automated_case_fixture","cases":cases,**extra})
        invalid = [{"name":"Bad bool","transaction":{"amount_vnd":False}}]
        self.assertEqual(edit(invalid).status_code,422)
        one={"name":"Partial","transaction":{"amount_vnd":0}}
        self.assertEqual(edit([one,one]).status_code,422)
        self.assertEqual(edit([one]*33).status_code,422)
        self.assertEqual(edit([one],expected_version=999).status_code,409)
        self.assertEqual(self.client.put(self.base+"/required-cases",json={"expected_version":p["version"],"actor":"fixture","cases":[]}).status_code,404)
        restored=self.client.get(self.base,headers=self.headers).json()
        self.assertEqual(restored["version"],p["version"])
        self.assertEqual(restored["required_cases"],[])


if __name__ == "__main__": unittest.main()
