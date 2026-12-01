"""S3 independent arithmetic and real API/state transitions on disposable SQLite."""
from copy import deepcopy
from datetime import timedelta
from concurrent.futures import ThreadPoolExecutor
import sqlite3
import json
from pathlib import Path
import tempfile
import unittest

from fastapi.testclient import TestClient
from app.main import create_app
from app.storage.sqlite import SQLiteStore
from app.sales.quotes import QuoteService
from app.sales.quote_math import calculate
from app.schemas import parse_timestamp
from data_tools.validate_sales_starter import decimal_expected
from tests.quote_fixtures import cases,setup_case,projection


class QuoteTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.store=SQLiteStore(Path(self.temp.name)/'quotes.sqlite3')
        self.app=create_app(store=self.store,provider=None)
        self.client=TestClient(self.app);self.addCleanup(self.client.close)
        self.service=self.app.state.quotes
        self.case=cases()[0];self.clock=parse_timestamp(self.case['at'])
        self.service.clock=lambda:self.clock
    def prepare(self,case=None):
        case=case or self.case;wid,cid,token,body=setup_case(self.store,case)
        self.base=f'/api/sales/{wid}/consult/{cid}/quotes';self.wid=wid;self.cid=cid;self.token=token;self.body=body
        self.h={'Authorization':'Bearer '+token};self.version=body['expected_version']
        return wid,cid,token,body
    def create(self):
        response=self.client.post(self.base,headers=self.h,json=self.body)
        self.assertEqual(response.status_code,200,response.text[:1500]);data=response.json();self.version=data['version'];self.q=data['quote'];return data
    def confirm(self,key='confirm_fixture',*,version=None,q=None,expected=None):
        q=q or self.q
        return self.client.post(self.base+'/'+q['id']+'/confirm',headers=self.h,json={
            'expected_version':self.version if expected is None else expected,'quote_version':q['version'] if version is None else version,
            'idempotency_key':key,'acknowledged_snapshot_hash':q['snapshot_hash']})
    def event(self,kind):
        response=self.client.post(self.base+'/'+self.q['id']+'/demo-event',headers=self.h,json={'expected_version':self.version,'kind':kind})
        self.assertEqual(response.status_code,200,response.text);self.version=response.json()['version']
    def test_all_18_cases_at_service_and_api_match_independent_decimal(self):
        for case in cases():
            with self.subTest(case=case['id']):
                self.clock=parse_timestamp(case['at']);self.service.deadline=lambda _,c=case:parse_timestamp(c['expires_at'])
                expected=decimal_expected(case)
                actual=calculate(case['lines'],shipping_vnd=case['shipping_fee_vnd'],promotion=case['promotion'],
                    context={k:v for k,v in case['context'].items() if k!='currency'},tax_included=True,other_charges_vnd=0,
                    budget_vnd=case['budget_vnd'],at=case['at'],expires_at=case['expires_at'])
                self.assertEqual(projection(actual),expected)
                self.prepare(case);self.create();self.assertEqual(projection(self.q),expected)
                serialized=json.dumps(self.store.get(self.wid)['workflow'])
                self.assertNotIn('"expected"',serialized);self.assertNotIn('"labels"',serialized)
    def test_confirm_is_draft_snapshot_and_replay_before_stale_version_or_expiry(self):
        self.prepare();self.create();before=deepcopy(self.q)
        result=self.confirm();self.assertEqual(result.status_code,200,result.text)
        order=result.json()['order'];self.assertEqual(order['payable_vnd'],320000);self.assertFalse(order['stock_reserved']);self.assertEqual(order['payment_status'],'not_connected')
        self.assertEqual(order['quote_snapshot']['snapshot_hash'],before['snapshot_hash'])
        self.clock+=timedelta(days=20)
        replay=self.confirm(expected=1);self.assertEqual(replay.status_code,200,replay.text)
        self.assertTrue(replay.json()['replayed']);self.assertEqual(replay.json()['order'],order)
        wf=self.store.get(self.wid)['workflow'];self.assertEqual(len([o for o in wf['orders'] if o['kind']=='quote_draft']),1)
        self.assertEqual(len(wf['quote_idempotency']),1);self.assertEqual(len(wf['quote_confirmations']),1)
    def test_same_key_other_payload_and_two_keys_same_quote_conflict(self):
        self.prepare();self.create();first=self.confirm();self.assertEqual(first.status_code,200,first.text)
        changed=self.confirm(version=2,expected=1);self.assertEqual(changed.status_code,409);self.assertEqual(changed.json()['detail']['code'],'idempotency_payload_conflict')
        second=self.confirm(key='different_key',expected=1);self.assertEqual(second.status_code,409);self.assertEqual(second.json()['detail']['code'],'quote_already_confirmed')
    def test_price_change_at_confirm_creates_new_quote_diff_and_requires_new_ack(self):
        self.prepare();self.create();old=deepcopy(self.q);self.event('price')
        response=self.confirm();self.assertEqual(response.status_code,409,response.text)
        data=response.json();self.assertEqual(data['code'],'quote_changed_review_required');self.assertEqual(data['diff']['payable_delta_vnd'],10000)
        self.assertEqual(data['quote']['payable_vnd'],330000);self.assertEqual(data['previous_quote']['payable_vnd'],320000)
        self.version=data['version'];self.q=data['quote']
        second=self.confirm(key='reviewed_new');self.assertEqual(second.status_code,200,second.text)
        self.assertEqual(second.json()['order']['payable_vnd'],330000)
        self.assertEqual(self.store.get(self.wid)['workflow']['quotes'][0]['snapshot_hash'],old['snapshot_hash'])
    def test_stock_policy_expiry_context_and_missing_inputs_are_revalidated(self):
        for kind in ('stock','policy','promotion'):
            with self.subTest(kind=kind):
                case=deepcopy(self.case);case['id']+='_'+kind;self.prepare(case);self.create();self.event(kind)
                r=self.confirm();self.assertEqual(r.status_code,409,r.text);self.assertTrue(r.json()['review_required'])
                if kind=='stock':self.assertEqual(r.json()['quote']['status'],'blocked')
        case=deepcopy(self.case);case['id']+='_time';self.prepare(case);self.create();self.clock+=timedelta(minutes=10)
        r=self.confirm();self.assertEqual(r.status_code,409,r.text);self.assertIn('inputs_changed_or_expired',self.store.get(self.wid)['workflow']['quotes'][0]['reasons'])
    def test_unknown_shipping_predicate_and_pending_policy_never_confirm(self):
        for index in (2,6):
            self.clock=parse_timestamp(cases()[index]['at']);self.prepare(cases()[index]);self.create()
            r=self.confirm();self.assertEqual(r.status_code,422,r.text)
        case=deepcopy(self.case);case['id']+='_review';self.prepare(case);self.body['allow_synthetic_fixture']=False;self.create()
        self.assertEqual(self.q['status'],'blocked');self.assertIn('policy_review_required',self.q['reasons'])
        self.assertEqual(self.confirm().status_code,422)
    def test_request_quantities_auth_and_native_legacy_bypass(self):
        self.prepare()
        bad=deepcopy(self.body);bad['quantities'][next(iter(bad['quantities']))]=0
        self.assertEqual(self.client.post(self.base,headers=self.h,json=bad).status_code,422)
        self.assertEqual(self.client.post(self.base,json=self.body).status_code,404)
        self.create()
        wrong=self.client.get(self.base+'/'+self.q['id'],headers={'Authorization':'Bearer wrong'})
        self.assertEqual(wrong.status_code,404)
        old=self.client.post('/api/sales/'+self.wid+'/orders',headers=self.h,json={'expected_version':self.version,'lines':[{'product_id':'charger_c20_a','quantity':1}]})
        self.assertEqual(old.status_code,422);self.assertEqual(old.json()['detail']['code'],'workflow_requires_versioned_service')

    def test_concurrent_same_key_returns_same_order_and_two_keys_cannot_double_confirm(self):
        self.prepare();self.create()
        with ThreadPoolExecutor(max_workers=4) as pool:
            results=list(pool.map(lambda _:self.confirm(key='concurrent_same'),range(4)))
        self.assertEqual([r.status_code for r in results],[200]*4)
        self.assertEqual(len({r.json()['order']['id'] for r in results}),1)
        case=deepcopy(self.case);case['id']+='_two_keys';self.prepare(case);self.create()
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(lambda key:self.confirm(key=key),['key_a','key_b']))
        self.assertEqual(sorted(r.status_code for r in results),[200,409])
        self.assertEqual(len(self.store.get(self.wid)['workflow']['quote_confirmations']),1)

    def test_failed_commit_leaves_no_order_confirmation_receipt_or_audit_fragment(self):
        self.prepare();self.create();before=self.store.get(self.wid)
        with self.store.connect() as db:db.execute("CREATE TRIGGER fail_draft BEFORE UPDATE ON projects BEGIN SELECT RAISE(ABORT,'injected_confirmation_failure'); END")
        body={'expected_version':self.version,'quote_version':self.q['version'],'idempotency_key':'retry_after_fault',
              'acknowledged_snapshot_hash':self.q['snapshot_hash']}
        with self.assertRaises(sqlite3.IntegrityError):self.service.confirm(self.wid,self.cid,self.q['id'],self.token,body)
        self.assertEqual(self.store.get(self.wid),before)
        with self.store.connect() as db:db.execute('DROP TRIGGER fail_draft')
        r=self.confirm(key='retry_after_fault');self.assertEqual(r.status_code,200,r.text)

    def test_restart_replay_and_cross_customer_workspace_access(self):
        self.prepare();self.create();first=self.confirm();self.assertEqual(first.status_code,200,first.text)
        reopened=QuoteService(SQLiteStore(self.store.path),clock=lambda:self.clock+timedelta(days=40))
        replay=reopened.confirm(self.wid,self.cid,self.q['id'],self.token,{'expected_version':1,'quote_version':1,
            'idempotency_key':'confirm_fixture','acknowledged_snapshot_hash':self.q['snapshot_hash']})
        self.assertTrue(replay['replayed']);self.assertEqual(replay['order'],first.json()['order'])
        data=self.store.get(self.wid);other=data['workflow']['conversations'][1]['id']
        response=self.client.get(f'/api/sales/{self.wid}/consult/{other}/quotes/{self.q["id"]}',headers=self.h)
        self.assertEqual(response.status_code,404)
        case=deepcopy(self.case);case['id']+='_other';wid,cid,token,_=setup_case(self.store,case)
        response=self.client.get(f'/api/sales/{wid}/consult/{cid}/quotes/{self.q["id"]}',headers={'Authorization':'Bearer '+token})
        self.assertEqual(response.status_code,404)

    def test_context_version_tax_fee_unknown_quantity_overflow_and_client_money_rejected(self):
        self.prepare();self.create()
        response=self.client.post(self.base+'/'+self.q['id']+'/context',headers=self.h,json={'expected_version':self.version,
            'context':{'channel':'web','funding_source':'wallet','uses_before':0,'flags':{}},'shipping_zone_id':None})
        self.assertEqual(response.status_code,200,response.text);self.version=response.json()['version']
        changed=self.confirm();self.assertEqual(changed.status_code,409,changed.text)
        self.assertIsNone(changed.json()['quote']['payable_vnd']);self.assertIn('shipping_unknown',changed.json()['quote']['reasons'])
        bad=deepcopy(self.body);bad['expected_version']=self.store.get(self.wid)['version'];bad['price_vnd']=1
        self.assertEqual(self.client.post(self.base,headers=self.h,json=bad).status_code,422)
        for missing in ('prices_include_tax','other_charges_vnd'):
            case=deepcopy(self.case);case['id']+='_'+missing;self.prepare(case)
            data=self.store.get(self.wid);data['workflow']['shop'][missing].update(value=None,status='unknown')
            # Update the fixture recommendation after a deliberate shop-input mutation.
            from app.sales.recommendations import data_fingerprint
            data['workflow']['recommendations'][-1]['data_fingerprint']=data_fingerprint(data['workflow'])
            self.store.put(self.wid,data,expected_version=data['version']);self.body['expected_version']+=1;self.create()
            self.assertIsNone(self.q['payable_vnd']);self.assertEqual(self.q['status'],'needs_clarification')
        args={'shipping_vnd':0,'promotion':None,'context':{},'tax_included':True,'other_charges_vnd':0,'at':self.case['at'],'expires_at':self.case['expires_at']}
        for quantity in (0,-1,True,1000):
            r=calculate([{'unit_price_vnd':1,'quantity':quantity,'stock':10000}],**args);self.assertEqual(r['status'],'blocked')
        r=calculate([{'unit_price_vnd':1_000_000_000_000,'quantity':999,'stock':999}],**args)
        self.assertEqual(r['status'],'blocked');self.assertIn('amount_overflow',r['reasons'])

    def test_explicit_voucher_removal_creates_reviewable_version_not_unknown_zero(self):
        case=cases()[6];self.clock=parse_timestamp(case['at']);self.prepare(case);self.create()
        self.assertIsNone(self.q['discount_vnd']);old=deepcopy(self.q)
        r=self.client.post(self.base+'/'+self.q['id']+'/revise',headers=self.h,json={
            'expected_version':self.version,'quantities':self.body['quantities'],'promotion_id':None,
            'shipping_zone_id':self.body['shipping_zone_id'],'context':{},'allow_synthetic_fixture':True})
        self.assertEqual(r.status_code,200,r.text);data=r.json();self.q=data['quote'];self.version=data['version']
        self.assertEqual(self.q['version'],2);self.assertIsNone(self.q['promotion_id']);self.assertEqual(self.q['discount_vnd'],0)
        self.assertEqual(self.q['payable_vnd'],240000);self.assertTrue(data['review_required'])
        self.assertEqual(self.store.get(self.wid)['workflow']['quotes'][0]['snapshot_hash'],old['snapshot_hash'])
        self.assertEqual(self.confirm(key='no_voucher_explicit').status_code,200)

    def test_needs_correction_after_quote_blocks_old_selection_and_over_budget(self):
        self.prepare();self.create()
        response=self.client.post(f'/api/sales/{self.wid}/consult/{self.cid}/corrections',headers=self.h,json={
            'expected_version':self.version,'message_id':'budget_correction','field':'budget_vnd','value':100000,
            'status':'known','constraint':'hard','note':'Khách hạ ngân sách tổng gồm phí giao.'})
        self.assertEqual(response.status_code,200,response.text);self.version=response.json()['version']
        r=self.confirm();self.assertEqual(r.status_code,409,r.text);self.assertEqual(r.json()['quote']['status'],'blocked')
        self.assertIn('hard_budget_exceeded',r.json()['quote']['reasons'])
        self.assertEqual(self.store.get(self.wid)['workflow']['orders'][-1]['kind'],'historical_synthetic')

    def test_refresh_reuses_latest_version_and_consumed_series_cannot_be_reopened(self):
        self.prepare();self.create();old=deepcopy(self.q);self.event('price')
        r=self.confirm();self.assertEqual(r.status_code,409,r.text);self.version=r.json()['version'];new=r.json()['quote']
        repeat=self.confirm();self.assertEqual(repeat.status_code,409,repeat.text)
        self.assertEqual(repeat.json()['quote']['id'],new['id'])
        self.assertEqual(len(self.store.get(self.wid)['workflow']['quotes']),2)
        self.q=new;done=self.confirm(key='new_version');self.assertEqual(done.status_code,200,done.text);self.version=done.json()['version']
        denied=self.confirm(key='try_old_series',q=old);self.assertEqual(denied.status_code,409)
        self.assertEqual(denied.json()['detail']['code'],'quote_already_confirmed')

    def test_ack_mismatch_tax_excluded_and_hard_compatibility_constraints(self):
        self.prepare();self.create()
        wrong=self.client.post(self.base+'/'+self.q['id']+'/confirm',headers=self.h,json={'expected_version':self.version,
            'quote_version':self.q['version'],'idempotency_key':'wrong_ack','acknowledged_snapshot_hash':'0'*64})
        self.assertEqual(wrong.status_code,409);self.assertEqual(len(self.store.get(self.wid)['workflow']['quote_idempotency']),0)
        case=deepcopy(self.case);case['id']+='_needs';self.prepare(case)
        data=self.store.get(self.wid);profile=data['workflow']['profiles'][-1];mid=data['workflow']['conversations'][-1]['messages'][0]['id']
        for field,value in [('product_type','charger_cable'),('device_id','device_c'),('use_case','basic_charging'),('has_cable',True)]:
            profile['slots'][field]={'value':value,'status':'known','constraint':'hard','evidence':[{'message_id':mid,'start':0,'end':4}]}
            data['workflow']['conversations'][-1]['messages'][0]['confirmed_updates'][field]={'value':value,'status':'known','constraint':'hard'}
        self.store.put(self.wid,data,expected_version=data['version']);self.body['expected_version']+=1;self.create()
        self.assertEqual(self.q['status'],'blocked');self.assertIn('selection_conflicts_needs',self.q['reasons'])
        args={'shipping_vnd':0,'promotion':None,'context':{},'tax_included':False,'other_charges_vnd':0,'at':self.case['at'],'expires_at':self.case['expires_at']}
        r=calculate([{'unit_price_vnd':100,'quantity':1,'stock':1}],**args)
        self.assertEqual(r['status'],'blocked');self.assertIsNone(r['payable_vnd'])

    def test_unknown_hard_need_and_equal_money_context_changes_still_require_review(self):
        self.prepare();self.create()
        data=self.store.get(self.wid);profile=data['workflow']['profiles'][-1];mid=data['workflow']['conversations'][-1]['messages'][0]['id']
        profile['slots']['product_type']={'value':None,'status':'unknown','constraint':'hard','evidence':[{'message_id':mid,'start':0,'end':4}]}
        self.version=self.store.put(self.wid,data,expected_version=data['version'])
        r=self.confirm();self.assertEqual(r.status_code,409,r.text)
        self.assertEqual(r.json()['quote']['status'],'needs_clarification');self.assertIn('hard_need_unknown',r.json()['quote']['reasons'])
        self.assertIn('need_slots',[c['field'] for c in r.json()['diff']['changes']])
        case=deepcopy(self.case);case['id']+='_equal_money';self.prepare(case);self.create()
        r=self.client.post(self.base+'/'+self.q['id']+'/context',headers=self.h,json={'expected_version':self.version,
            'context':dict(self.body['context'],flags={'shop_member':True}),'shipping_zone_id':self.body['shipping_zone_id']})
        self.version=r.json()['version'];r=self.confirm();self.assertEqual(r.status_code,409,r.text)
        self.assertTrue(r.json()['review_required']);self.assertEqual(r.json()['diff']['payable_delta_vnd'],0)
        self.assertIn('context_snapshot',[c['field'] for c in r.json()['diff']['changes']])

    def test_auth_before_replay_and_replay_keeps_original_order_after_later_events(self):
        self.prepare();self.create();first=self.confirm();self.assertEqual(first.status_code,200,first.text)
        data=self.store.get(self.wid);data['workflow']['orders'][-1]['events'].append({'kind':'internal_note','at':self.clock.isoformat(),'source':'synthetic_later_event'})
        self.store.put(self.wid,data,expected_version=data['version'])
        self.assertEqual(self.confirm().json()['order'],first.json()['order'])
        body={'expected_version':1,'quote_version':self.q['version'],'idempotency_key':'confirm_fixture','acknowledged_snapshot_hash':self.q['snapshot_hash']}
        for headers in ({},{'Authorization':'Bearer wrong'}):
            self.assertEqual(self.client.post(self.base+'/'+self.q['id']+'/confirm',headers=headers,json=body).status_code,404)

    def test_input_versions_expired_shipping_policy_and_consumed_series(self):
        self.prepare();self.create()
        self.assertEqual(self.q['input_versions'][self.q['promotion_id']],1)
        self.assertEqual(self.q['input_versions'][self.q['shipping_zone_id']],1)
        original=deepcopy(self.q);self.event('price');r=self.confirm();self.q=r.json()['quote'];self.version=r.json()['version']
        r=self.confirm(key='consume_latest');self.assertEqual(r.status_code,200,r.text);self.version=r.json()['version']
        for suffix,payload in [('revalidate',{'expected_version':self.version}),('context',{'expected_version':self.version,'context':{},'shipping_zone_id':None})]:
            r=self.client.post(self.base+'/'+original['id']+'/'+suffix,headers=self.h,json=payload)
            self.assertEqual(r.status_code,409,r.text);self.assertEqual(r.json()['detail']['code'],'quote_already_confirmed')
        case=deepcopy(self.case);case['id']+='_ship_policy';self.prepare(case);self.create()
        data=self.store.get(self.wid)
        next(p for p in data['workflow']['policies'] if p['topic']=='shipping')['effective_to']=self.clock.isoformat()
        self.version=self.store.put(self.wid,data,expected_version=data['version'])
        r=self.confirm();self.assertEqual(r.status_code,409,r.text);self.assertEqual(r.json()['quote']['status'],'blocked')
        self.assertIn('shipping_policy_changed',r.json()['quote']['reasons'])

    def test_native_consultation_quote_and_unrelated_contact_preserve_business_validity(self):
        from app.sales.quote_demo import bundle,INTRO
        from app.sales.importer import commit,preview
        inputs=bundle();token='synthetic_native_quote_secret_not_real'
        imported=commit(self.store,inputs,name='Native S2 to S3',import_key='native_s3',token=token,preview_digest=preview(inputs)['digest'])
        wid=imported['workspace_id'];h={'Authorization':'Bearer '+token};base='/api/sales/'+wid+'/consult'
        r=self.client.post(base,headers=h,json={'expected_version':1,'customer_id':'customer_demo_1','message_id':'native_intro','role':'customer','mode':'rules','text':INTRO})
        self.assertEqual(r.status_code,200,r.text);d=r.json();cid=d['conversation']['id']
        choice=next(c for c in d['recommendation']['choices'] if 'charger_c20_a' in c['product_ids'])
        body={'expected_version':d['version'],'recommendation_id':d['recommendation']['id'],'choice_id':choice['id'],
            'quantities':{oid:1 for oid in choice['offer_ids']},'shipping_zone_id':'zone_a','promotion_id':'promo_percent',
            'context':{'channel':'web','funding_source':'wallet','uses_before':0},'allow_synthetic_fixture':True}
        r=self.client.post(base+'/'+cid+'/quotes',headers=h,json=body);self.assertEqual(r.status_code,200,r.text);q=r.json()['quote']
        self.assertEqual(q['status'],'ready_for_draft');self.assertEqual(q['payable_vnd'],320000)
        r=self.client.post(base+'/'+cid+'/messages',headers=h,json={'expected_version':r.json()['version'],'message_id':'contact_only','role':'customer','mode':'rules','text':'Đừng liên hệ hay gọi lại nhé.'})
        self.assertEqual(r.status_code,200,r.text)
        r=self.client.post(base+'/'+cid+'/quotes/'+q['id']+'/confirm',headers=h,json={'expected_version':r.json()['version'],
            'quote_version':q['version'],'idempotency_key':'native_confirm','acknowledged_snapshot_hash':q['snapshot_hash']})
        self.assertEqual(r.status_code,200,r.text);self.assertEqual(r.json()['order']['payable_vnd'],320000)
        # A new basket can fail stock, then the seller explicitly selects B.
        latest=self.client.get(base+'/'+cid,headers=h).json();body.update(expected_version=latest['version'],recommendation_id=latest['recommendation']['id'])
        r=self.client.post(base+'/'+cid+'/quotes',headers=h,json=body);self.assertEqual(r.status_code,200,r.text);q=r.json()['quote']
        path=base+'/'+cid+'/quotes/'+q['id'];event=self.client.post(path+'/demo-event',headers=h,json={'expected_version':r.json()['version'],'kind':'stock'}).json()
        r=self.client.post(path+'/confirm',headers=h,json={'expected_version':event['version'],'quote_version':q['version'],'idempotency_key':'stock_old',
            'acknowledged_snapshot_hash':q['snapshot_hash']});self.assertEqual(r.status_code,409,r.text);self.assertEqual(r.json()['quote']['status'],'blocked')
        analyzed=self.client.post(base+'/'+cid+'/analyze',headers=h,json={'expected_version':r.json()['version'],'mode':'rules'}).json()
        replacement=next(c for c in analyzed['recommendation']['choices'] if 'charger_c20_b' in c['product_ids'] and 'cable_cc' in c['product_ids'])
        body.update(expected_version=analyzed['version'],recommendation_id=analyzed['recommendation']['id'],choice_id=replacement['id'],quantities={oid:1 for oid in replacement['offer_ids']})
        r=self.client.post(base+'/'+cid+'/quotes',headers=h,json=body);self.assertEqual(r.status_code,200,r.text);q=r.json()['quote']
        self.assertEqual(q['payable_vnd'],300000);self.assertEqual(q['status'],'ready_for_draft')
        r=self.client.post(base+'/'+cid+'/quotes/'+q['id']+'/confirm',headers=h,json={'expected_version':r.json()['version'],'quote_version':q['version'],
            'idempotency_key':'stock_replacement','acknowledged_snapshot_hash':q['snapshot_hash']})
        self.assertEqual(r.status_code,200,r.text);self.assertEqual(r.json()['order']['payable_vnd'],300000)

    def test_legacy_orders_are_explicitly_items_only_and_cannot_be_confirmed_as_quote(self):
        r=self.client.post('/api/sales',json={'name':'Legacy scope fixture','demo':True});d=r.json();wid=d['id'];h={'Authorization':'Bearer '+d['workspace_token']}
        r=self.client.post('/api/sales/'+wid+'/orders',headers=h,json={'expected_version':d['version'],'lines':[{'product_id':'demo_headset','quantity':1}],'note':''})
        self.assertEqual(r.status_code,200,r.text);order=r.json()['order']
        self.assertEqual(order['kind'],'legacy_draft');self.assertEqual(order['amount_basis'],'items_only_legacy')
        self.assertIsNone(order['payable_vnd']);self.assertFalse(order['quote_ready'])
        r=self.client.post('/api/sales/'+wid+'/consult/fake/quotes/'+order['id']+'/confirm',headers=h,json={
            'expected_version':1,'quote_version':1,'idempotency_key':'legacy_no_upgrade','acknowledged_snapshot_hash':'0'*64})
        self.assertEqual(r.status_code,422,r.text)

    def test_f07_finite_comparison_uses_payable_and_reports_addon_as_increase(self):
        from decimal import Decimal
        from app.sales.data_adapter import record,value
        from app.sales.recommendations import data_fingerprint
        case=deepcopy(self.case);case['id']+='_compare';case['budget_vnd']=None
        case['lines']=case['lines'][:1];case['lines'][0]['unit_price_vnd']=280000;case['promotion']=None
        self.prepare(case);data=self.store.get(self.wid);wf=data['workflow'];sid=wf['offers'][0]['source_ids'][0]
        cable=next(o for o in wf['offers'] if o['product_id']=='cable_cc');cable['price_vnd']=value(60000,sid,'comparison_cable_price')
        promo=record('comparison_promo',wf['shop']['id'],sid)|{'version':1,'basis':'items_subtotal','spec':dict(self.case['promotion'],min_amount_vnd=320000)}
        wf['promotions'].append(promo);rec=wf['recommendations'][-1];second=deepcopy(rec['choices'][0]);second['id']='comparison_extra_item'
        second['offer_ids'].append(cable['id']);second['product_ids'].append(cable['product_id']);second['names'].append('Synthetic optional cable')
        rec['choices'].append(second)
        from app.sales.workflow import validate_workflow
        wf,errors=validate_workflow(wf);self.assertEqual(errors,[]);data['workflow']=wf
        wf['recommendations'][-1]['data_fingerprint']=data_fingerprint(wf)
        self.body['expected_version']=self.store.put(self.wid,data,expected_version=data['version']);self.create();baseline=deepcopy(self.q)
        self.body.update(expected_version=self.version,choice_id=second['id'],promotion_id=promo['id'],quantities={oid:1 for oid in second['offer_ids']})
        self.create();candidate=deepcopy(self.q)
        expected_old=Decimal(280000)+Decimal(20000);expected_new=Decimal(280000)+Decimal(60000)-Decimal(30000)+Decimal(20000)
        compare=f'/api/sales/{self.wid}/consult/{self.cid}/compare-quotes'
        r=self.client.post(compare,headers=self.h,json={'expected_version':self.version,'quote_ids':[baseline['id'],candidate['id']]})
        self.assertEqual(r.status_code,200,r.text);rows=r.json()['comparisons']
        self.assertEqual(rows[0]['quote']['payable_vnd'],int(expected_old));self.assertEqual(rows[1]['quote']['payable_vnd'],int(expected_new))
        self.assertEqual(rows[1]['payable_delta_vnd'],int(expected_new-expected_old));self.assertEqual(rows[1]['direction'],'increase')
        self.assertTrue(rows[1]['comparable']);self.assertTrue(r.json()['finite_candidates'])
        self.assertEqual(self.client.post(compare,json={'expected_version':self.version,'quote_ids':[baseline['id'],candidate['id']]}).status_code,404)
        self.assertEqual(self.client.post(compare,headers=self.h,json={'expected_version':self.version,'quote_ids':[baseline['id'],baseline['id']]}).status_code,422)
        r=self.client.post(self.base+'/'+candidate['id']+'/context',headers=self.h,json={'expected_version':self.version,'context':{},'shipping_zone_id':None});self.version=r.json()['version']
        r=self.client.post(compare,headers=self.h,json={'expected_version':self.version,'quote_ids':[baseline['id'],candidate['id']]})
        self.assertEqual(r.status_code,200,r.text);self.assertFalse(r.json()['comparisons'][1]['comparable']);self.assertIsNone(r.json()['comparisons'][1]['payable_delta_vnd'])
        self.assertIsNone(r.json()['comparisons'][1]['quote']['payable_vnd'])

    def test_known_delivery_need_cannot_be_bypassed_by_selecting_cheaper_zone(self):
        self.prepare();self.create();data=self.store.get(self.wid);profile=data['workflow']['profiles'][-1]
        profile['slots']['shipping_zone']={'value':'zone_a','status':'known','constraint':'context',
            'evidence':[{'message_id':data['workflow']['conversations'][-1]['messages'][0]['id'],'start':0,'end':4}]}
        self.version=self.store.put(self.wid,data,expected_version=data['version'])
        r=self.client.post(self.base+'/'+self.q['id']+'/revise',headers=self.h,json={
            'expected_version':self.version,'quantities':self.body['quantities'],'promotion_id':self.body['promotion_id'],
            'shipping_zone_id':'pickup','context':self.body['context'],'allow_synthetic_fixture':True})
        self.assertEqual(r.status_code,200,r.text);self.assertEqual(r.json()['quote']['status'],'blocked')
        self.assertIn('shipping_zone_conflicts_profile',r.json()['quote']['reasons'])

    def test_fixed_threshold_below_and_exact_have_independent_decimal_totals(self):
        from decimal import Decimal
        for amount in (199999,200000):
            case=deepcopy(cases()[5]);case['id']+='_threshold_'+str(amount)
            case['lines'][0].update(unit_price_vnd=amount,quantity=1);case['shipping_fee_vnd']=0;case['budget_vnd']=None
            case['context']['flags']={'shop_member':True}
            expected_discount=Decimal(20000) if Decimal(amount)>=Decimal(200000) else Decimal(0)
            expected_total=Decimal(amount)-expected_discount
            self.prepare(case);self.create()
            self.assertEqual(self.q['status'],'ready_for_draft');self.assertEqual(self.q['discount_vnd'],int(expected_discount))
            self.assertEqual(self.q['payable_vnd'],int(expected_total))
            result=calculate(case['lines'],shipping_vnd=0,promotion=case['promotion'],context={k:v for k,v in case['context'].items() if k!='currency'},
                tax_included=True,other_charges_vnd=0,at=case['at'],expires_at=case['expires_at'])
            self.assertEqual(result['discount_vnd'],int(expected_discount));self.assertEqual(result['payable_vnd'],int(expected_total))


if __name__=='__main__':unittest.main()
