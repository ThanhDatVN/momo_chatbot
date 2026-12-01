"""S4 technical acceptance. Synthetic expected invariants specified before outputs."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from app.main import create_app
from app.sales.care import CareService, CareError
from app.sales.care_demo import bundle
from app.sales.care_models import CaseCreate, CaseAction, ManualEvent, GapCreate, GapAction, ManualTask, TaskAction
from app.sales.importer import commit, preview
from app.sales.workflow import validate_workflow, digest
from app.storage.sqlite import SQLiteStore, AuthorizationError


class CareTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup)
        self.store = SQLiteStore(Path(temp.name) / 'care.sqlite3')
        self.token = 'synthetic_care_secret_not_a_real_token_123'
        self.bundle = bundle()
        imported = commit(self.store, self.bundle, name='Care tests', import_key='care_test', token=self.token,
                          preview_digest=preview(self.bundle)['digest'])
        self.wid, self.cid = imported['workspace_id'], 'care_demo'
        self.app = create_app(store=self.store, provider=None)
        self.client = TestClient(self.app); self.addCleanup(self.client.close)
        self.service = self.app.state.care
        self.service.clock = lambda: datetime(2026, 11, 28, 10, tzinfo=timezone.utc)
        self.base = f'/api/sales/{self.wid}/care/{self.cid}'
        self.headers = {'Authorization': 'Bearer ' + self.token}

    def data(self): return self.store.get(self.wid)
    def version(self): return self.data()['version']
    def req_span(self):
        m = next(c for c in self.data()['workflow']['conversations'] if c['id'] == self.cid)['messages'][0]
        return {'message_id': m['id'], 'start': 0, 'end': len(m['text'])}
    def body(self, model, key, **fields):
        return model(expected_version=self.version(), idempotency_key=key, actor='Nhân viên demo', **fields).model_dump(mode='json')
    def create_body(self, key='create', **fields):
        defaults = dict(order_id='order_demo_1', issue_kind='refund', issue='Khách báo lỗi, yêu cầu hoàn', request=self.req_span(),
                        next_action='Xác minh lỗi và quyền lợi lúc mua, giao người duyệt', handoff_reason='Hoàn tiền cần người có quyền quyết định')
        return self.body(CaseCreate, key, **(defaults | fields))
    def create(self, **fields):
        response = self.client.post(self.base+'/cases', headers=self.headers, json=self.create_body(**fields))
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()['case']
    def action(self, case, action, key, **fields):
        return self.client.post(self.base+'/cases/'+case['id']+'/actions', headers=self.headers,
            json=self.body(CaseAction, key, action=action, reason=fields.pop('reason', 'Ghi nhận xử lý'), **fields))
    def saved_case(self, case):
        r = self.client.get(self.base+'/cases/'+case['id'], headers=self.headers)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def test_wrong_order_and_missing_order_do_not_invent_or_leak(self):
        before = self.data()
        for oid in ('wrong_order_code', 'order_other_workspace'):
            r = self.client.post(self.base+'/cases', headers=self.headers, json=self.create_body(order_id=oid))
            self.assertEqual((r.status_code, r.json()['detail']['code']), (404, 'record_not_found'))
            r = self.client.get(self.base+'?order_id='+oid, headers=self.headers)
            self.assertEqual(r.status_code, 404)
        self.assertEqual(self.data(), before)
        case = self.create(order_id=None)
        self.assertIsNone(case['order_id']); self.assertIn('order_missing', case['escalation_reasons'])

    def test_workspace_customer_order_conversation_case_and_gap_isolation(self):
        case = self.create()
        for headers in ({}, {'Authorization':'Bearer wrong_token'}):
            for url in (self.base, self.base+'/cases/'+case['id']):
                self.assertEqual(self.client.get(url, headers=headers).status_code, 404)
            self.assertEqual(self.client.post(self.base+'/cases', headers=headers, json=self.create_body()).status_code, 404)
        other = commit(self.store, self.bundle, name='Other', import_key='other_care', token='another_synthetic_long_secret_12345', preview_digest=preview(self.bundle)['digest'])
        self.assertEqual(self.client.get(f"/api/sales/{other['workspace_id']}/care/{self.cid}", headers=self.headers).status_code, 404)
        data = self.data(); conv = deepcopy(data['workflow']['conversations'][-1]); conv['id'] = 'different_customer_conv'; conv['customer_id'] = 'customer_demo_2'; conv['order_id'] = None
        data['workflow']['conversations'].append(conv); self.store.put(self.wid, data, expected_version=data['version'])
        wrong = f'/api/sales/{self.wid}/care/{conv["id"]}'
        self.assertNotIn('order_demo_1', [o['id'] for o in self.client.get(wrong, headers=self.headers).json()['orders']])
        self.assertEqual(self.client.get(wrong+'?order_id=order_demo_1', headers=self.headers).status_code, 404)
        for suffix in ('', '/actions', '/gaps', '/tasks'):
            if not suffix:
                response = self.client.get(wrong+'/cases/'+case['id'], headers=self.headers)
            elif suffix == '/actions':
                response = self.client.post(wrong+'/cases/'+case['id']+suffix, headers=self.headers, json=self.body(CaseAction, 'cross', action='assign', reason='test', owner='A'))
            elif suffix == '/gaps':
                response = self.client.post(wrong+'/cases/'+case['id']+suffix, headers=self.headers, json=self.gap_body())
            else:
                response = self.client.post(wrong+'/cases/'+case['id']+suffix, headers=self.headers, json=self.task_body())
            self.assertEqual(response.status_code, 404, response.text)
        response = self.client.post(wrong+'/orders/order_demo_1/events', headers=self.headers, json=self.event_body())
        self.assertEqual(response.status_code, 404)

    def test_missing_carrier_and_manual_events_never_become_shipping_or_payment_truth(self):
        context = self.client.get(self.base+'?order_id=order_demo_1', headers=self.headers).json()
        order = context['order']
        self.assertEqual(order['kind'], 'historical_synthetic')
        self.assertIsNone(order['shipping_verified']); self.assertIsNone(order['payment_verified'])
        self.assertTrue(all(e['display_origin'] == 'synthetic' for e in order['events']))
        before = deepcopy(self.data()['workflow']['orders'][0])
        body = self.event_body(kind='payment_report')
        r = self.client.post(self.base+'/orders/order_demo_1/events', headers=self.headers, json=body)
        self.assertEqual(r.status_code, 200, r.text)
        after = self.data()['workflow']['orders'][0]
        self.assertEqual(before['status'], after['status']); self.assertEqual(before['payment_status'], after['payment_status'])
        self.assertEqual(after['events'][-1]['origin'], 'manual')
        self.assertEqual(after['events'][-1]['source'], 'Điện thoại, nhân viên ghi lại')
        self.assertIsNotNone(after['events'][-1]['recorded_at']); self.assertIsNotNone(after['events'][-1]['source_id'])
        self.assertIsNone(r.json()['order']['payment_verified'])
        forged = body | {'origin': 'payment_provider'}
        self.assertEqual(self.client.post(self.base+'/orders/order_demo_1/events', headers=self.headers, json=forged).status_code, 422)
        self.assertEqual(self.client.post(self.base+'/orders/order_demo_1/events', headers=self.headers, json=body).json()['event'], r.json()['event'])
        self.assertEqual(len(self.data()['workflow']['orders'][0]['events']), len(before['events'])+1)

    def event_body(self, key='manual_event', **fields):
        return self.body(ManualEvent, key, **(dict(kind='delivery_report', at='2026-11-28T09:00:00+07:00', source='Điện thoại, nhân viên ghi lại', note='Khách báo đã nhận; chưa có hãng vận chuyển xác minh') | fields))

    def test_event_future_rejected_and_only_real_provider_origins_can_verify(self):
        response = self.client.post(self.base+'/orders/order_demo_1/events', headers=self.headers, json=self.event_body(at='2027-01-01T00:00:00+07:00'))
        self.assertEqual(response.status_code, 422)
        order = deepcopy(self.data()['workflow']['orders'][0]); order.update(origin='shop', kind='historical_shop')
        order['events'] = [{'at':'2026-11-27T10:00:00+07:00','kind':'delivered','source':'authenticated carrier import', 'origin':'carrier'}]
        self.assertEqual(self.service.order_view(order)['shipping_verified']['kind'], 'delivered')
        order['events'][0]['origin'] = 'manual'
        self.assertIsNone(self.service.order_view(order)['shipping_verified'])
        order['events'][0]['origin'] = 'carrier'; order['kind'] = 'quote_draft'
        self.assertIsNone(self.service.order_view(order)['shipping_verified'])
        order.update(origin='synthetic',kind='historical_synthetic')
        view=self.service.order_view(order)
        self.assertIsNone(view['shipping_verified']);self.assertEqual(view['events'][0]['display_origin'],'synthetic')

    def test_policy_at_purchase_differs_from_current_and_snapshot_survives_changes(self):
        case = self.create(); packet = self.saved_case(case)['handoff']
        self.assertEqual(packet['policy_at_handoff']['basis'], 'historical_interval')
        self.assertEqual([p['id'] for p in packet['policy_at_handoff']['applicable']], ['returns_v1'])
        self.assertEqual([p['id'] for p in packet['policy_at_handoff']['current_reference']], ['returns_v2'])
        data = self.data(); next(p for p in data['workflow']['policies'] if p['id']=='returns_v1')['text'] = 'Changed today'
        self.store.put(self.wid, data, expected_version=data['version'])
        reloaded = self.saved_case(case)['handoff']
        self.assertEqual(reloaded['policy_at_handoff'], packet['policy_at_handoff'])
        self.assertNotEqual(reloaded['policy_now']['applicable'], packet['policy_at_handoff']['applicable'])

    def test_missing_purchase_policy_undated_policy_or_exception_requires_human(self):
        data = self.data()
        stored_policy = deepcopy(next(p for p in data['workflow']['policies'] if p['id']=='returns_v1'))
        for p in data['workflow']['policies']:
            if p['id'] == 'returns_v1': p['effective_from'], p['effective_to'] = None, None
        self.store.put(self.wid, data, expected_version=data['version'])
        case = self.create(exception_requested=True)
        self.assertEqual(case['policy_context']['basis'], 'purchase_policy_missing')
        self.assertEqual(case['policy_context']['applicable'], [])
        self.assertTrue({'purchase_policy_missing','human_approval_required'}.issubset(case['escalation_reasons']))
        self.assertEqual(case['status'], 'new'); self.assertIsNone(case['owner'])
        # An immutable snapshot supplied by the historical order is usable even
        # after the current policy version has changed.
        data = self.data(); order = data['workflow']['orders'][0]
        order['purchase_policy_snapshots'] = [stored_policy]
        self.store.put(self.wid, data, expected_version=data['version'])
        newer = self.client.post(self.base+'/cases', headers=self.headers, json=self.create_body('snapshot')).json()['case']
        self.assertEqual(newer['policy_context']['basis'], 'purchase_snapshot')

    def test_refund_handoff_has_context_and_separates_request_agreement_and_draft(self):
        messages = self.bundle['conversations'][-1]['messages']; staff = messages[1]; draft = messages[2]
        staff_span = {'message_id':staff['id'], 'start':0, 'end':len(staff['text'])}
        case = self.create(shop_agreements=[staff_span])
        h = self.saved_case(case)['handoff']
        self.assertEqual(h['customer_need'], messages[0]['text'])
        self.assertEqual(h['shop_agreed'][0]['text'], staff['text'])
        self.assertNotIn(draft['text'], str(h)); self.assertIn('human_approval_required', h['escalation_reasons'])
        for field in ('customer_id','conversation_id','issue','evidence','sources','missing','handoff_reason','next_action','status','order_at_handoff','policy_at_handoff'):
            self.assertTrue(h[field], field)
        self.assertIsNone(h['owner']); self.assertTrue(h['no_refund_or_outbound_action'])
        self.assertEqual(h['order_at_handoff']['payment_status'], 'simulated_not_provider_verified')
        invalid = self.create_body('draft_agreement', shop_agreements=[dict(message_id=draft['id'], start=0, end=len(draft['text']))])
        self.assertEqual(self.client.post(self.base+'/cases', headers=self.headers, json=invalid).json()['detail']['code'], 'agreement_requires_staff')
        invalid = self.create_body('staff_request', request=staff_span)
        self.assertEqual(self.client.post(self.base+'/cases', headers=self.headers, json=invalid).json()['detail']['code'], 'request_requires_customer')

    def test_lifecycle_requires_owner_and_explicit_resolution_reopen_keeps_context(self):
        case = self.create(); original = self.saved_case(case)['handoff']
        self.assertEqual(self.action(case,'waiting_shop','no_owner',next_action='Chờ duyệt').status_code, 422)
        self.assertEqual(self.action(case,'assign','no_owner_assign').status_code, 422)
        self.assertEqual(self.action(case,'assign','assign',owner='Lan').status_code, 200)
        self.assertEqual(self.action(case,'waiting_customer','wc',next_action='Chờ khách gửi ảnh lỗi').status_code, 200)
        self.assertEqual(self.action(case,'record_action','done_check',reason='Đã đối chiếu policy v1; chưa cấp ngoại lệ').status_code, 200)
        self.assertEqual(self.action(case,'waiting_shop','ws',next_action='Shop kiểm tra ảnh và duyệt cách xử lý').status_code, 200)
        self.assertEqual(self.action(case,'resolve','unconfirmed',reason='Đã viết bản trả lời').status_code, 422)
        self.assertEqual(self.action(case,'resolve','resolved',reason='Người phụ trách xác nhận đã xử lý lỗi theo thỏa thuận',work_confirmed=True).status_code, 200)
        self.assertEqual(self.action(case,'record_action','closed_note').status_code, 409)
        self.assertEqual(self.action(case,'reopen','missing_next').status_code, 422)
        reopened = self.action(case,'reopen','reopen',reason='Khách bổ sung lỗi mới',next_action='Lan đối chiếu thông tin mới')
        self.assertEqual(reopened.status_code, 200, reopened.text)
        now = self.saved_case(case)['handoff']
        self.assertEqual(now['status'], 'assigned'); self.assertEqual(now['owner'], 'Lan')
        self.assertEqual(now['history'][-1]['action'], 'reopen'); self.assertEqual(now['history'][-1]['reason'], 'Khách bổ sung lỗi mới')
        self.assertTrue(any(e['work_confirmed'] for e in now['history']))
        for key in ('customer_need','shop_agreed','order_at_handoff','policy_at_handoff','sources','evidence','missing'):
            self.assertEqual(now[key], original[key], key)
        self.assertEqual(now['actions_taken'], ['Đã đối chiếu policy v1; chưa cấp ngoại lệ'])

    def test_repeated_stale_concurrent_requests_and_reload_keep_one_case_and_history(self):
        body = self.create_body()
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: self.service.create(self.wid,self.cid,self.token,body), range(4)))
        self.assertEqual(len({r['case']['id'] for r in results}), 1)
        self.assertEqual(len(self.data()['workflow']['cases']), 1)
        self.assertEqual(sum(r['replayed'] for r in results), 3)
        changed = body | {'issue':'Different payload'}
        self.assertEqual(self.client.post(self.base+'/cases',headers=self.headers,json=changed).status_code, 409)
        self.assertEqual(self.client.post(self.base+'/cases',headers=self.headers,json=body|{'idempotency_key':'new_stale'}).status_code, 409)
        case = results[0]['case']; action = self.body(CaseAction,'assign',action='assign',owner='Lan',reason='Đã nhận')
        initial = self.service.action(self.wid,self.cid,case['id'],self.token,action)
        reopened = CareService(SQLiteStore(self.store.path),clock=self.service.clock)
        replay = reopened.action(self.wid,self.cid,case['id'],self.token,action)
        self.assertTrue(replay['replayed']); self.assertEqual(replay['case'], initial['case'])
        self.assertEqual(len(reopened.get(self.wid,self.cid,case['id'],self.token)['case']['history']),2)
        with self.assertRaises(AuthorizationError): reopened.create(self.wid,self.cid,'wrong',body)

    def test_sql_fault_rolls_back_case_receipt_and_audit_together(self):
        before = self.data()
        with self.store.connect() as db:
            db.execute("CREATE TRIGGER fail_care BEFORE UPDATE ON projects BEGIN SELECT RAISE(ABORT, 'test fault'); END")
        with self.assertRaises(sqlite3.IntegrityError):
            self.service.create(self.wid,self.cid,self.token,self.create_body())
        self.assertEqual(self.data(), before)

    def test_gaps_dedupe_observations_require_review_and_never_change_policy(self):
        case = self.create(); policy_before = deepcopy(self.data()['workflow']['policies'])
        endpoint = self.base+'/cases/'+case['id']+'/gaps'; body = self.gap_body()
        initial = self.client.post(endpoint,headers=self.headers,json=body)
        self.assertEqual(initial.status_code,200,initial.text); gap = initial.json()['gap']
        replay = self.client.post(endpoint,headers=self.headers,json=body)
        self.assertEqual(len(replay.json()['gap']['observation_ids']),1)
        second = self.client.post(endpoint,headers=self.headers,json=self.gap_body('gap_2')).json()['gap']
        self.assertEqual(gap['id'],second['id']); self.assertEqual(len(second['observation_ids']),2)
        action = self.base+'/gaps/'+gap['id']+'/actions'
        publish = self.body(GapAction,'premature',action='publish',reason='test')
        self.assertEqual(self.client.post(action,headers=self.headers,json=publish).status_code,422)
        review = self.body(GapAction,'review',action='review',reason='Đã đối chiếu độc lập',proposed_value='Kiểm tra điều kiện v1 khi mua',reviewed_source_ids=['conversations'])
        self.assertEqual(self.client.post(action,headers=self.headers,json=review).status_code,422)
        review['reviewed_source_ids']=['shop']
        self.assertEqual(self.client.post(action,headers=self.headers,json=review).status_code,200)
        published = self.client.post(action,headers=self.headers,json=self.body(GapAction,'publish',action='publish',reason='Ghi chú đã review'))
        self.assertEqual(published.status_code,200,published.text)
        self.assertEqual(published.json()['gap']['status'],'published'); self.assertFalse(published.json()['policy_changed'])
        self.assertEqual(self.data()['workflow']['policies'],policy_before)
        self.assertEqual(len(self.saved_case(case)['gaps']),1)

    def gap_body(self,key='gap'):
        return self.body(GapCreate,key,entity_type='policy',entity_id='returns_v1',field='eligibility',question='Cần đối chiếu điều kiện nào?',evidence=self.req_span(),dependency='Quyết định quyền lợi',owner='Lan')

    def task_body(self,key='task',**fields):
        return self.body(ManualTask,key,**(dict(title='Kiểm tra nguồn và policy',owner='Lan',due_at='2026-11-29T16:00:00+07:00',evidence=self.req_span())|fields))

    def test_manual_task_requires_owner_due_and_does_not_grant_contact_or_extract_promises(self):
        data = self.data(); customer = next(c for c in data['workflow']['customers'] if c['id']=='customer_demo_1'); customer['can_contact'].update(value=False,status='known')
        self.store.put(self.wid,data,expected_version=data['version']); case=self.create()
        endpoint=self.base+'/cases/'+case['id']+'/tasks'; body=self.task_body()
        for field in ('owner','due_at'):
            invalid=body.copy();invalid.pop(field)
            self.assertEqual(self.client.post(endpoint,headers=self.headers,json=invalid).status_code,422)
        response=self.client.post(endpoint,headers=self.headers,json=body)
        self.assertEqual(response.status_code,200,response.text); task=response.json()['task']
        self.assertEqual(task['source_kind'],'manual_internal');self.assertEqual(task['timezone'],'Asia/Saigon')
        self.assertTrue(task['internal_only']);self.assertFalse(response.json()['contact_permission_granted'])
        from app.schemas import parse_timestamp
        self.assertEqual(parse_timestamp(task['due_at']),parse_timestamp('2026-11-29T16:00:00+07:00'))
        self.assertFalse(self.data()['workflow']['customers'][0]['can_contact']['value'])
        self.action(case,'assign','assign',owner='Lan')
        self.assertEqual(self.action(case,'resolve','pending_work',work_confirmed=True).json()['detail']['code'],'unresolved_case_tasks')
        close=self.client.post(self.base+'/tasks/'+task['id']+'/actions',headers=self.headers,json=self.body(TaskAction,'task_done',action='done',reason='Đã kiểm nguồn'))
        self.assertEqual(close.status_code,200,close.text)
        self.assertEqual(self.action(case,'resolve','now_done',work_confirmed=True).status_code,200)
        draft=self.bundle['conversations'][-1]['messages'][-1]
        invalid=self.task_body('unsent',evidence=dict(message_id=draft['id'],start=0,end=len(draft['text'])))
        self.assertEqual(self.client.post(endpoint,headers=self.headers,json=invalid).json()['detail']['code'],'unsent_draft_cannot_source_task')

    def test_quote_draft_is_not_purchase_and_receipt_replay_is_immutable_after_care_event(self):
        from tests.quote_fixtures import cases, setup_case
        from app.sales.quotes import QuoteService
        from app.schemas import parse_timestamp
        fixture=cases()[0]; quotes=QuoteService(self.store,clock=lambda:parse_timestamp(fixture['at']))
        wid,cid,token,body=setup_case(self.store,fixture)
        q=quotes.create(wid,cid,token,body)
        confirm=dict(expected_version=q['version'],quote_version=q['quote']['version'],idempotency_key='receipt',acknowledged_snapshot_hash=q['quote']['snapshot_hash'])
        result=quotes.confirm(wid,cid,q['quote']['id'],token,confirm); original=deepcopy(result['order'])
        care=CareService(self.store,clock=self.service.clock)
        c=care.context(wid,cid,token,original['id'])
        self.assertFalse(c['order']['is_purchase']);self.assertIsNone(c['order']['payment_verified'])
        self.assertEqual(c['policy_context']['basis'],'draft_reference_only');self.assertEqual(c['policy_context']['applicable'],[])
        event=ManualEvent(expected_version=result['version'],idempotency_key='new_event',actor='Lan',kind='shop_note',at='2026-11-28T09:00:00+07:00',source='Nhân viên',note='Nháp chưa mua').model_dump(mode='json')
        care.event(wid,cid,original['id'],token,event)
        replay=quotes.confirm(wid,cid,q['quote']['id'],token,confirm)
        self.assertEqual(replay['order'],original)
        self.assertEqual(len(self.store.get(wid)['workflow']['orders'][-1]['events']),len(original['events'])+1)
        self.assertEqual(replay['order']['kind'],'quote_draft');self.assertFalse(replay['order']['stock_reserved'])

    def test_bad_spans_cross_customer_snapshot_and_nonstaff_agreements_fail_validation(self):
        invalid=self.create_body(request=dict(message_id='care_request',start=0,end=9999))
        self.assertEqual(self.client.post(self.base+'/cases',headers=self.headers,json=invalid).status_code,422)
        case=self.create();wf=self.data()['workflow'];wf['cases'][0]['order_snapshot']['customer_id']='customer_demo_2'
        self.assertIn('cross_customer_join',{e['code'] for e in validate_workflow(wf)[1]})
        wf=self.data()['workflow'];wf['cases'][0]['shop_agreements']=[self.req_span()]
        self.assertIn('agreement_requires_staff_evidence',{e['code'] for e in validate_workflow(wf)[1]})

    def test_import_rejects_care_derived_records_and_replays_pre_s4_receipt(self):
        forged=deepcopy(self.bundle);forged['care_idempotency']=[{'key':'fake','fingerprint':'fake','result':{}}]
        result=preview(forged)
        self.assertFalse(result['valid']);self.assertEqual(result['errors'][0]['code'],'derived_records_require_service')
        # Reconstruct the actual S3 wire shape independently of compatibility
        # helpers, then simulate its persisted import receipt in a temp DB.
        old=deepcopy(preview(self.bundle)['bundle'])
        old.pop('care_idempotency');old.pop('gaps');old.pop('quote_mutations')
        for order in old['orders']:
            order.pop('purchase_policy_snapshots')
            order['events']=[{k:event[k] for k in ('at','kind','source')} for event in order['events']]
        data=self.data();data['import_receipt']['payload_hash']=digest({'bundle_digest':digest(old),'name':'Care tests'})
        self.store.put(self.wid,data,expected_version=data['version']);before=self.data()
        replay=commit(self.store,self.bundle,name='Care tests',import_key='care_test',token=self.token,preview_digest=preview(self.bundle)['digest'])
        self.assertTrue(replay['replayed']);self.assertEqual(self.data(),before)


if __name__ == '__main__': unittest.main()
