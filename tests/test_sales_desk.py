"""S5 state projection and atomic retry invariants on disposable SQLite."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import timedelta
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from app.main import create_app
from app.schemas import parse_timestamp
from app.sales.quotes import QuoteService, QuoteError
from app.sales.importer import commit, preview
from app.sales.care_demo import bundle
from app.storage.sqlite import SQLiteStore, AuthorizationError
from tests.quote_fixtures import cases, setup_case


class DeskTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)/'s5.sqlite3'; self.store = SQLiteStore(self.path)
        self.wid,self.cid,self.token,self.body = setup_case(self.store,cases()[0])
        self.app = create_app(store=self.store,provider=None)
        self.client = TestClient(self.app); self.addCleanup(self.client.close)
        self.q = self.app.state.quotes; self.clock = parse_timestamp(cases()[0]['at'])
        self.q.clock = lambda:self.clock
        self.headers = {'Authorization':'Bearer '+self.token}
        self.url = f'/api/sales/{self.wid}/desk'
    def data(self): return self.store.get(self.wid)
    def row(self):
        response = self.client.get(self.url,headers=self.headers)
        self.assertEqual(response.status_code,200,response.text)
        return next(r for r in response.json()['rows'] if r['conversation_id']==self.cid)
    def test_queue_is_authorized_read_only_and_has_concrete_next_step(self):
        before = self.data(); row = self.row()
        self.assertEqual((row['state'],row['action']),('choices','choices'))
        self.assertTrue(row['reason']); self.assertEqual(self.data(),before)
        self.assertEqual(self.client.get(self.url).status_code,404)
        self.assertEqual(self.client.get(self.url,headers={'Authorization':'Bearer wrong'}).status_code,404)
    def test_queue_detects_expiry_without_mutating_quote(self):
        q = self.q.create(self.wid,self.cid,self.token,self.body)['quote']
        data = self.data(); next(x for x in data['workflow']['quotes'] if x['id']==q['id'])['expires_at']='2020-01-01T00:00:00Z'
        self.store.put(self.wid,data,expected_version=data['version']); before=self.data()
        row=self.row(); self.assertIn('quote_stale',row['tags']);self.assertEqual(row['action'],'quote')
        self.assertEqual(self.data(),before)
    def test_quote_create_replays_before_version_and_after_restart(self):
        body=self.body|{'idempotency_key':'create_once'}
        first=self.q.create(self.wid,self.cid,self.token,body)
        q=QuoteService(SQLiteStore(self.path),clock=lambda:self.clock+timedelta(days=1))
        replay=q.create(self.wid,self.cid,self.token,body)
        self.assertTrue(replay['replayed']);self.assertEqual(first['quote'],replay['quote'])
        self.assertEqual(len(self.data()['workflow']['quotes']),1)
        with self.assertRaises(AuthorizationError):q.create(self.wid,self.cid,'wrong',body)
        with self.assertRaises(QuoteError) as error:q.create(self.wid,self.cid,self.token,body|{'shipping_zone_id':None})
        self.assertEqual(error.exception.code,'idempotency_payload_conflict')
    def test_concurrent_create_and_event_retry_have_one_effect(self):
        body=self.body|{'idempotency_key':'create_concurrent'}
        with ThreadPoolExecutor(2) as pool:results=list(pool.map(lambda _:self.q.create(self.wid,self.cid,self.token,body),range(2)))
        self.assertEqual(results[0]['quote']['id'],results[1]['quote']['id'])
        qid=results[0]['quote']['id']; event={'expected_version':self.data()['version'],'idempotency_key':'price_once','kind':'price'}
        first=self.q.demo_event(self.wid,self.cid,qid,self.token,event); before=self.data()
        replay=self.q.demo_event(self.wid,self.cid,qid,self.token,event)
        self.assertTrue(replay['replayed']);self.assertEqual(self.data(),before)
        self.assertEqual(len(self.data()['workflow']['quote_mutations']),2)
    def test_receipt_failure_rolls_back_quote_and_source(self):
        before=self.data(); original=self.q.checked
        def fail(data,kind):
            original(data,kind)
            if kind=='record_quote_mutation_receipt':raise RuntimeError('receipt_fault')
        with patch.object(self.q,'checked',side_effect=fail):
            with self.assertRaises(RuntimeError):self.q.create(self.wid,self.cid,self.token,self.body|{'idempotency_key':'rollback'})
        self.assertEqual(self.data(),before)
    def test_import_rejects_mutation_receipts_and_replays_s4_shape(self):
        b=bundle(); normalized=preview(b)['bundle']; forged=deepcopy(b);forged['quote_mutations']=[{'key':'fake'}]
        self.assertFalse(preview(forged)['valid'])
        imported=commit(self.store,b,name='S4 compatibility',import_key='old_s4',token=self.token,preview_digest=preview(b)['digest'])
        wid=imported['workspace_id'];data=self.store.get(wid);normalized.pop('quote_mutations')
        from app.sales.workflow import digest
        data['import_receipt']['payload_hash']=digest({'bundle_digest':digest(normalized),'name':'S4 compatibility'})
        self.store.put(wid,data,expected_version=data['version']);before=self.store.get(wid)
        self.assertTrue(commit(self.store,b,name='S4 compatibility',import_key='old_s4',token=self.token,preview_digest=preview(b)['digest'])['replayed'])
        self.assertEqual(self.store.get(wid),before)
    def test_queue_waiting_shop_overdue_and_completed_tasks(self):
        b=bundle(); imported=commit(self.store,b,name='Care queue',import_key='care_queue',token=self.token,preview_digest=preview(b)['digest'])
        self.wid,self.cid=imported['workspace_id'],'care_demo';self.url=f'/api/sales/{self.wid}/desk'
        care=self.app.state.care
        def body(key,**fields):return {'expected_version':self.data()['version'],'idempotency_key':key,'actor':'Lan',**fields}
        message=next(c for c in b['conversations'] if c['id']==self.cid)['messages'][0]
        span={'message_id':message['id'],'start':0,'end':len(message['text'])}
        c=care.create(self.wid,self.cid,self.token,body('case',order_id='order_demo_1',issue_kind='human',issue='Cần shop kiểm tra',request=span,shop_agreements=[],unknowns=['Thiếu ảnh'],next_action='Kiểm tra ảnh',handoff_reason='Shop xác minh',exception_requested=False))['case']
        care.action(self.wid,self.cid,c['id'],self.token,body('assign',action='assign',reason='Nhận việc',owner='Lan',next_action=None,work_confirmed=False))
        care.action(self.wid,self.cid,c['id'],self.token,body('wait',action='waiting_shop',reason='Chờ shop',owner=None,next_action='Shop xem ảnh',work_confirmed=False))
        self.assertIn('waiting_shop',self.row()['tags'])
        task=care.manual_task(self.wid,self.cid,c['id'],self.token,body('task',title='Kiểm tra ảnh',owner='Lan',due_at='2020-01-01T09:00:00+07:00',evidence=span))['task']
        row=self.row();self.assertIn('overdue',row['tags']);self.assertEqual(row['case_id'],c['id'])
        care.task_action(self.wid,self.cid,task['id'],self.token,body('done',action='done',reason='Đã kiểm tra'))
        self.assertNotIn('overdue',self.row()['tags']);self.assertIn('waiting_shop',self.row()['tags'])
