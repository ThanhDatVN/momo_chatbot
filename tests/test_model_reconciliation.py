import json
from pathlib import Path
import tempfile
import unittest
import subprocess
import sys

from app.model_reconciliation import plan_reconciliation
from app.operations import restore_database
from app.storage.sqlite import SQLiteStore


class ReconciliationPlanTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup);self.path=Path(temp.name)
        self.original=SQLiteStore(self.path/'source.sqlite3');self.restored=self.path/'restored.sqlite3'
        self.evidence={'operator':'Invented operator','source_note':'Synthetic billing test, not a provider invoice',
            'period_end':'2026-11-29T00:00:00Z','billed_microusd':0,'includes_all_project_calls':True}

    def test_missing_billing_stays_blocked_and_never_changes_hold(self):
        restore_database(self.original.path,self.restored);before=self.restored.read_bytes()
        plan=plan_reconciliation(self.restored)
        self.assertIn('billing_evidence_required',plan['blockers']);self.assertFalse(plan['opens_model_access'])
        self.assertEqual(before,self.restored.read_bytes())

    def test_union_of_snapshot_and_latest_ledger_preserves_maximum_reservations(self):
        self.original.reserve(provider='test_double',model='not_billed',model_result=False,prompt_hash='test',maximum_microusd=100000)
        restore_database(self.original.path,self.restored)
        self.original.reserve(provider='test_double',model='not_billed',model_result=False,prompt_hash='later',maximum_microusd=200000)
        before=(self.restored.read_bytes(),self.original.path.read_bytes())
        plan=plan_reconciliation(self.restored,self.original.path,self.evidence)
        self.assertEqual(plan['recorded_or_reserved_microusd'],300000);self.assertEqual(plan['union_call_count'],2)
        self.assertIn('unresolved_call_usage',plan['blockers']);self.assertFalse(plan['opens_model_access'])
        self.assertEqual(before,(self.restored.read_bytes(),self.original.path.read_bytes()))

    def test_operator_evidence_can_prepare_review_but_never_unlocks(self):
        restore_database(self.original.path,self.restored)
        plan=plan_reconciliation(self.restored,billing_evidence=self.evidence|{'billed_microusd':250000})
        self.assertTrue(plan['ready_for_operator_review']);self.assertFalse(plan['opens_model_access'])
        self.assertEqual(plan['remaining_upper_bound_microusd'],4750000)
        self.assertEqual(SQLiteStore(self.restored).budget()['charged_or_reserved_microusd'],5000000)

    def test_identity_conflict_and_exhausted_budget_are_explicit_blockers(self):
        call=self.original.reserve(provider='test_double',model='not_billed',model_result=False,prompt_hash='test',maximum_microusd=100)
        restore_database(self.original.path,self.restored)
        with self.original.connect() as db:db.execute('UPDATE calls SET model=? WHERE id=?',('conflict',call))
        plan=plan_reconciliation(self.restored,self.original.path,self.evidence|{'billed_microusd':5000000})
        self.assertIn('ledger_record_identity_conflict',plan['blockers']);self.assertIn('global_budget_exhausted',plan['blockers'])

    def test_cli_writes_only_new_private_plan_and_keeps_ledger_and_hold(self):
        restore_database(self.original.path,self.restored);before=self.restored.read_bytes()
        target=self.path/'review-plan.json'
        command=[sys.executable,'-m','app.model_reconciliation','--database',str(self.restored),'--output',str(target)]
        first=subprocess.run(command,capture_output=True,text=True,encoding='utf-8')
        self.assertEqual(first.returncode,0,first.stderr);self.assertFalse(json.loads(first.stdout)['opens_model_access'])
        plan=target.read_bytes();self.assertIn('billing_evidence_required',json.loads(plan)['blockers'])
        self.assertNotEqual(subprocess.run(command,capture_output=True).returncode,0);self.assertEqual(target.read_bytes(),plan)
        served=Path(__file__).resolve().parents[1]/'app/static/reconciliation-forbidden-test.json'
        self.assertNotEqual(subprocess.run(command[:-1]+[str(served)],capture_output=True).returncode,0)
        self.assertFalse(served.exists());self.assertEqual(self.restored.read_bytes(),before)


if __name__=='__main__':unittest.main()
