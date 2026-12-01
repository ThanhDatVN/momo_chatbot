from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from app.operations import backup_database, restore_database, verify_database
from app.sales.data_adapter import starter_bundle
from app.sales.importer import commit, preview
from app.request_limits import RequestQuota
from app.storage.sqlite import SQLiteStore
from app.main import create_app
from fastapi.testclient import TestClient


class SalesRecoveryTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.path=Path(temp.name);self.store=SQLiteStore(self.path/'original.sqlite3')
        p=preview(starter_bundle())
        self.wid=commit(self.store,p['bundle'],name='Invented recovery shop',import_key='test_import',
                        token='test_only_secret_'*3,preview_digest=p['digest'])['workspace_id']

    def test_verify_is_read_only_and_preserves_source_bytes(self):
        before=self.store.path.read_bytes();report=verify_database(self.store.path)
        self.assertEqual(report['sales_workspaces'],1);self.assertEqual(report['sales_graphs'],'ok')
        self.assertNotIn(self.wid,str(report));self.assertEqual(self.store.path.read_bytes(),before)

    def test_invalid_graph_is_rejected_and_incomplete_backup_is_removed(self):
        data=self.store.get(self.wid);data['workflow']['offers'][0]['product_id']='missing_product'
        self.store.put(self.wid,data,expected_version=data['version'])
        destination=self.path/'bad-copy.sqlite3'
        with self.assertRaisesRegex(ValueError,'invalid_sales_workflow'):backup_database(self.store.path,destination)
        self.assertFalse(destination.exists());self.assertTrue(self.store.path.exists())

    def test_authorization_corruption_fails_verification(self):
        with self.store.connect() as db:db.execute('DELETE FROM access_tokens WHERE project_id=?',(self.wid,))
        with self.assertRaisesRegex(ValueError,'database_authorization_join_invalid'):verify_database(self.store.path)

    def test_quota_survives_backup_restore_and_paid_calls_are_held(self):
        limits=[('workspace',self.wid,60,1)]
        self.assertEqual(RequestQuota(self.store,clock=lambda:100).reserve(limits),0)
        destination=self.path/'restored.sqlite3';report=restore_database(self.store.path,destination)
        restored=SQLiteStore(destination)
        self.assertTrue(report['recovery_budget_hold']);self.assertEqual(restored.budget()['charged_or_reserved_microusd'],5_000_000)
        self.assertGreater(RequestQuota(restored,clock=lambda:100).reserve(limits),0)
        self.assertEqual(restored.get(self.wid),self.store.get(self.wid))
        self.assertTrue(restored.authorized(self.wid,'test_only_secret_'*3))

    def test_restore_failure_does_not_leave_unheld_database_or_overwrite_existing(self):
        destination=self.path/'failed.sqlite3'
        with patch.object(SQLiteStore,'reserve',side_effect=sqlite3.OperationalError('injected')):
            with self.assertRaises(sqlite3.OperationalError):restore_database(self.store.path,destination)
        self.assertFalse(destination.exists())
        destination.write_bytes(b'keep this existing file')
        with self.assertRaises(FileExistsError):restore_database(self.store.path,destination)
        self.assertEqual(destination.read_bytes(),b'keep this existing file')

    def test_restore_disables_model_backends_even_with_separate_canonical_ledger(self):
        for exhausted in (False,True):
            with self.subTest(exhausted=exhausted):
                if exhausted:self.store.reserve(provider='test_double',model='not_billed',model_result=False,prompt_hash='unit',maximum_microusd=5_000_000)
                destination=self.path/('guarded_'+str(exhausted)+'.sqlite3');restore_database(self.store.path,destination)
                with patch('app.main.configured_backend',side_effect=AssertionError('must not configure a provider')):
                    app=create_app(store=SQLiteStore(destination),sales_backend=object())
                self.assertIsNone(app.state.sales.assistant.backend)
                self.assertIsNone(app.state.consultations.proposals.backend)
                self.assertIsNone(app.state.projects.provider)
                with TestClient(app) as client:
                    caps=client.get('/api/workspace').json()
                    self.assertTrue(caps['recovery_reconciliation_required']);self.assertFalse(caps['provider_configured'])


if __name__=='__main__':unittest.main()
