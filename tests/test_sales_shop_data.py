"""R2 HTTP acceptance using invented shop input, never a real owner's approval."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from fastapi.testclient import TestClient
from app.main import create_app
from app.sales.workflow import validate_workflow
from app.storage.sqlite import SQLiteStore


def shop_input():
    return {'source': 'Invented R2 test records; not real shop evidence',
        'shop': {'name': 'Test shop', 'prices_include_tax': True, 'other_charges_vnd': 0},
        'devices': [{'id': 'test_phone', 'name': 'Test Phone 42', 'attributes': {'connector': 'usb_c'}}],
        'products': [{'id': 'test_charger', 'name': 'Test charger', 'attributes': {'category': 'charger', 'output_connector': 'usb_c'},
                      'price_vnd': 150000, 'stock': 8, 'stock_basis': 'sellable', 'active': True}],
        'customers': [{'id': 'test_customer', 'name': 'Invented customer', 'phone': None, 'email': None, 'can_contact': None}],
        'policies': [{'id': 'policy_'+topic, 'topic': topic, 'text': 'Invented policy '+topic,
                      'effective_from': None, 'effective_to': None} for topic in ('shipping','tax','stock','payment','returns','warranty')],
        'shipping': [{'id': 'pickup', 'policy_id': 'policy_shipping', 'fee_vnd': 0}]}


class ShopDataTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)/'shop.sqlite3'; self.store = SQLiteStore(self.path)
        self.client = TestClient(create_app(store=self.store, provider=None)); self.addCleanup(self.client.close)
        self.headers = {'Authorization': 'Bearer '+'r2_test_secret_'*4}
        self.create_body = {'name': 'Test shop', 'source': 'Invented test operator'}
        r = self.client.post('/api/sales/shops/create1', json=self.create_body, headers=self.headers)
        self.assertEqual(r.status_code, 200, r.text)
        self.wid = r.json()['workspace_id']; self.base = '/api/sales/'+self.wid; self.count = 0

    def doc(self): return self.store.get(self.wid)

    def post(self, suffix, body, status=200):
        r = self.client.post(self.base+suffix, json=body, headers=self.headers)
        self.assertEqual(r.status_code, status, r.text[:1600]); return r.json()

    def prepared(self, payload):
        p = self.post('/data/preview', {'data': payload, 'expected_version': self.doc()['version']})
        self.count += 1
        return {'data': p['data'], 'expected_version': p['version'], 'preview_digest': p['digest'], 'idempotency_key': 'data_'+str(self.count)}

    def edit(self, payload): return self.post('/data/commit', self.prepared(payload))

    def review_body(self):
        view = self.client.get(self.base+'/data', headers=self.headers).json()
        return {'expected_version': view['version'], 'targets': [{k:t[k] for k in ('group','id','digest')} for t in view['review_targets']],
                'reviewer': 'Invented test operator', 'checked_against_source': True, 'idempotency_key': 'review_'+str(view['version'])}

    def ready(self):
        self.edit(shop_input()); self.post('/data/review', self.review_body())

    def consult(self):
        self.detail = self.post('/consult', {'customer_id': 'test_customer', 'message_id': 'shop_first', 'mode': 'rules',
            'text': 'Cần sạc cơ bản cho Test Phone 42, đã có cáp C-C. Ngân sách tối đa 350k cả ship, nhận tại shop.',
            'role': 'customer', 'expected_version': self.doc()['version']})
        self.cid = self.detail['conversation']['id']
        self.assertEqual(self.detail['profile']['slots']['device_id']['value'], 'test_phone')
        return self.detail

    def quote(self):
        rec = self.detail['recommendation']; choice = rec['choices'][0]
        return self.post('/consult/'+self.cid+'/quotes', {'expected_version': self.doc()['version'],
            'recommendation_id': rec['id'], 'choice_id': choice['id'], 'quantities': {o:1 for o in choice['offer_ids']},
            'shipping_zone_id': 'pickup', 'promotion_id': None, 'context': {}, 'allow_synthetic_fixture': False})['quote']

    def confirm(self, q, status=200):
        return self.post('/consult/'+self.cid+'/quotes/'+q['id']+'/confirm', {'expected_version': self.doc()['version'],
            'quote_version': q['version'], 'acknowledged_snapshot_hash': q['snapshot_hash'], 'idempotency_key': 'confirm_'+q['id']}, status)

    def test_create_is_atomic_idempotent_and_unknown_is_not_zero(self):
        before = self.doc(); shop = before['workflow']['shop']
        self.assertFalse(before['demo']); self.assertEqual(shop['origin'], 'shop')
        self.assertIsNone(shop['other_charges_vnd']['value']); self.assertEqual(shop['review']['status'], 'pending')
        r = self.client.post('/api/sales/shops/create1', json=self.create_body, headers=self.headers)
        self.assertTrue(r.json()['replayed']); self.assertEqual(self.doc(), before)
        r = self.client.post('/api/sales/shops/create1', json=self.create_body|{'name':'Changed'}, headers=self.headers)
        self.assertEqual(r.status_code, 409); self.assertEqual(self.doc(), before)

    def test_preview_is_read_only_and_commit_keeps_source_pending(self):
        before = deepcopy(self.doc()); body = self.prepared(shop_input()); self.assertEqual(before, self.doc())
        result = self.post('/data/commit', body); doc = self.doc(); wf = doc['workflow']
        self.assertEqual(result['version'], before['version']+1)
        self.assertEqual(wf['customers'][0]['can_contact']['status'], 'unknown')
        self.assertEqual(wf['offers'][0]['review']['status'], 'pending')
        source = wf['sources'][-1]; self.assertEqual(source['origin'], 'shop'); self.assertEqual(len(source['sha256']),64)
        self.assertEqual(doc['products'][0]['price_vnd'], 150000)
        self.assertFalse(validate_workflow(wf)[1])

    def test_commit_retry_survives_restart_and_rejects_key_reuse(self):
        body = self.prepared(shop_input()); self.post('/data/commit', body); before = self.doc()
        with TestClient(create_app(store=SQLiteStore(self.path), provider=None)) as client:
            r = client.post(self.base+'/data/commit', json=body, headers=self.headers)
        self.assertEqual(r.status_code, 200); self.assertTrue(r.json()['replayed']); self.assertEqual(self.doc(), before)
        body['data']['source'] = 'different input'; self.post('/data/commit', body,409); self.assertEqual(self.doc(), before)

    def test_changed_preview_and_concurrent_version_are_rejected_without_writes(self):
        body = self.prepared(shop_input()); before=self.doc()
        bad=deepcopy(body);bad['data']['products'][0]['price_vnd']=1
        self.post('/data/commit',bad,409);self.assertEqual(self.doc(),before)
        self.edit({'source':'Second operator','customers':shop_input()['customers']})
        before=self.doc();self.post('/data/commit',body,409);self.assertEqual(self.doc(),before)

    def test_forged_review_and_derived_records_cannot_be_imported(self):
        before=self.doc();payload=shop_input();payload['quotes']=[]
        self.post('/data/preview',{'data':payload,'expected_version':before['version']},422)
        payload=shop_input();payload['products'][0]['review']={'status':'approved'}
        self.post('/data/preview',{'data':payload,'expected_version':before['version']},422)
        payload=shop_input();payload['shipping'][0]['policy_id']='not_here'
        self.post('/data/preview',{'data':payload,'expected_version':before['version']},422)
        self.assertEqual(before,self.doc())

    def test_review_binds_exact_records_and_requires_attestation(self):
        self.edit(shop_input()); body=self.review_body();before=self.doc()
        bad=deepcopy(body);bad['targets'][0]['digest']='0'*64
        self.post('/data/review',bad,409);self.assertEqual(before,self.doc())
        self.post('/data/review',body|{'checked_against_source':False},422)
        self.post('/data/review',body);before=self.doc();self.assertTrue(self.post('/data/review',body)['replayed'])
        self.assertEqual(before,self.doc());self.assertEqual(before['workflow']['offers'][0]['review']['reviewer'],'Invented test operator')

    def test_unreviewed_shop_quote_stays_blocked(self):
        self.edit(shop_input());self.consult();q=self.quote()
        self.assertIn('policy_review_required',q['reasons']);self.assertEqual(q['status'],'blocked')
        self.confirm(q,422);self.assertEqual(self.doc()['workflow']['orders'],[])

    def test_full_shop_customer_quote_care_journey_keeps_draft_snapshot(self):
        self.ready();self.consult();q=self.quote();self.assertEqual(q['status'],'ready_for_draft',q['reasons'])
        self.assertEqual(q['payable_vnd'],150000);order=self.confirm(q)['order'];snapshot=deepcopy(order)
        policy=shop_input()['policies'][4]|{'text':'Revised test returns policy'}
        self.edit({'source':'Later invented policy','policies':[policy]})
        r=self.client.get(self.base+'/care/'+self.cid+'?order_id='+order['id'],headers=self.headers)
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(r.json()['policy_context']['basis'],'draft_reference_only')
        self.assertFalse(r.json()['order']['is_purchase'])
        self.assertEqual(r.json()['policy_context']['current_reference'][0]['text'],'Revised test returns policy')
        self.assertEqual(next(p for p in snapshot['quote_snapshot']['policy_snapshots'] if p['topic']=='returns')['text'],'Invented policy returns')
        self.assertEqual(self.doc()['workflow']['orders'][0],snapshot)
        self.assertEqual(self.confirm(q)['order'],snapshot)

    def test_product_edit_resets_review_stales_recommendation_and_revalidates_quote(self):
        self.ready();self.consult();q=self.quote();old_sources=self.doc()['workflow']['facts'][1]['source_ids']
        product=shop_input()['products'][0]|{'price_vnd':200000}
        self.edit({'source':'Later invented price','products':[product]})
        wf=self.doc()['workflow'];offer=wf['offers'][0]
        self.assertEqual(offer['version'],2);self.assertEqual(offer['review']['status'],'pending')
        self.assertTrue(set(old_sources).issubset(wf['facts'][1]['source_ids']))
        r=self.client.get(self.base+'/consult/'+self.cid,headers=self.headers).json();self.assertTrue(r['recommendation']['stale'])
        result=self.confirm(q,409);self.assertIn('policy_review_required',result['quote']['reasons'])
        self.assertEqual(self.doc()['workflow']['orders'],[]);self.assertFalse(validate_workflow(self.doc()['workflow'])[1])

    def test_customer_consent_is_shared_with_care(self):
        self.ready();self.consult()
        self.edit({'source':'Invented opt out','customers':[shop_input()['customers'][0]|{'can_contact':False}]})
        r=self.client.get(self.base+'/care/'+self.cid,headers=self.headers)
        self.assertEqual(r.status_code,200,r.text)
        self.assertFalse(r.json()['customer']['can_contact']['value'])

    def test_authentication_covers_reads_preview_mutation_review_and_export(self):
        body=self.prepared(shop_input());before=self.doc()
        for path,method,payload in [('/data','get',None),('/data/preview','post',{'data':shop_input(),'expected_version':1}),
            ('/data/commit','post',body),('/data/review','post',self.review_body()),('/export','get',None)]:
            kwargs={'json':payload} if payload is not None else {}
            r=getattr(self.client,method)(self.base+path,**kwargs);self.assertEqual(r.status_code,404,r.text)
        self.assertEqual(before,self.doc())

    def test_entry_routes_keep_legacy_available(self):
        self.assertIn('sales-data.js',self.client.get('/').text)
        self.assertIn('sales-data.js',self.client.get('/sales-data').text)
        self.assertIn('sales.js',self.client.get('/sales-legacy').text)


if __name__=='__main__':unittest.main()
