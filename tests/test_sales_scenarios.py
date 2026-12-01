"""Synthetic library: graph/import/role isolation and native consultation/quote outputs."""
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.main import create_app
from app.storage.sqlite import SQLiteStore
from app.schemas import parse_timestamp
from app.sales.scenario_data import catalog,scenario_bundle,PACK,AT
from app.sales.importer import preview

ROOT=Path(__file__).resolve().parents[1]


class ScenarioDataTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.store=SQLiteStore(Path(self.temp.name)/'scenarios.sqlite3');self.app=create_app(store=self.store,provider=None)
        self.app.state.quotes.clock=lambda:parse_timestamp(AT)
        self.client=TestClient(self.app);self.addCleanup(self.client.close)
    def load(self,id):
        selected=scenario_bundle(id);self.selected=selected;self.token='synthetic_scenario_token_not_real_'+id;self.headers={'Authorization':'Bearer '+self.token}
        pre=self.client.post('/api/sales/imports/preview',json={'bundle':selected['bundle']}).json()
        r=self.client.post('/api/sales/imports/scenario_'+id,headers=self.headers,json={'name':selected['scenario']['title'],'bundle':pre['bundle'],'preview_digest':pre['digest']})
        self.assertEqual(r.status_code,200,r.text);self.wid=r.json()['workspace_id'];self.cid=selected['scenario']['conversation_id']
        self.base=f'/api/sales/{self.wid}/consult/{self.cid}';return selected

    def test_manifest_and_all_40_input_bundles_are_valid_without_derived_results(self):
        pack=PACK.parent;manifest=json.loads((pack/'manifest.json').read_text(encoding='utf-8'))
        for name,meta in manifest['files'].items():
            raw=(pack/name).read_bytes();self.assertEqual(sha256(raw).hexdigest(),meta['sha256']);self.assertEqual(len(raw),meta['bytes'])
        self.assertEqual(manifest['generator_sha256'],sha256((ROOT/'data_tools/build_sales_scenarios.py').read_bytes()).hexdigest())
        self.assertEqual(len(catalog()),40);self.assertEqual(sum(s['capability']=='care_inputs_only' for s in catalog()),8)
        for s in catalog():
            with self.subTest(scenario=s['id']):
                selected=scenario_bundle(s['id']);bundle=selected['bundle'];self.assertTrue(preview(bundle)['valid'])
                self.assertEqual((len(bundle['offers']),len(bundle['customers']),len(bundle['orders'])),(28,12,9))
                for group in ('quotes','profiles','recommendations','cases','tasks','quote_confirmations','quote_idempotency'):
                    self.assertEqual(bundle[group],[])
                self.assertNotIn('"expected"',json.dumps(selected));self.assertNotIn('"labels"',json.dumps(selected))
                self.assertTrue(all(o['kind']=='historical_synthetic' and not o['stock_reserved'] for o in bundle['orders']))

    def test_runtime_can_load_from_inputs_only_and_public_api_never_returns_labels(self):
        isolated=Path(self.temp.name)/'inputs';shutil.copytree(PACK,isolated)
        with patch('app.sales.scenario_data.PACK',isolated):
            self.assertEqual(len(catalog()),40);self.assertEqual(scenario_bundle('pickup')['scenario']['id'],'pickup')
        response=self.client.get('/api/sales/imports/scenarios');self.assertEqual(response.status_code,200);self.assertEqual(len(response.json()['scenarios']),40)
        r=self.client.get('/api/sales/imports/scenarios/member_unknown');self.assertEqual(r.status_code,200,r.text)
        self.assertNotIn('money_expected',r.text);self.assertNotIn('assertions',r.text)
        self.assertEqual(self.client.get('/api/sales/imports/scenarios/does_not_exist').status_code,404)

    def test_all_32_native_consultations_and_independent_money_fixtures(self):
        labels={r['scenario_id']:r for r in json.loads((PACK.parent/'labels/behavior.json').read_text(encoding='utf-8'))}
        outcomes=[]
        for s in catalog():
            if s['capability']=='care_inputs_only':continue
            with self.subTest(scenario=s['id']):
                selected=self.load(s['id']);label=labels[s['id']];self.assertEqual(label['review_status'],'pending_human_review')
                r=self.client.post(self.base+'/analyze',headers=self.headers,json={'expected_version':1,'mode':'rules'})
                self.assertEqual(r.status_code,200,r.text);result=r.json();rec=result['recommendation'];slots=result['profile']['slots'];checks=label['assertions']
                for field,v in checks.get('slots',{}).items():self.assertEqual(slots[field]['value'],v)
                for field,v in checks.get('slot_status',{}).items():self.assertEqual(slots[field]['status'],v)
                if 'question_field' in checks:self.assertEqual(rec['question']['field'],checks['question_field'])
                if 'state' in checks:self.assertEqual(rec['state'],checks['state'])
                if 'choice_unknown_field' in checks:
                    self.assertTrue(any(c['field']==checks['choice_unknown_field'] and c['status']=='unknown' for choice in rec['choices'] for c in choice['checks']))
                expected=deepcopy(label['money_expected']);row={'scenario_id':s['id'],'consultation_state':rec['state'],'passed':True}
                if expected is not None:
                    # The fixture expected was written with Decimal before any product output.
                    scoped_offers={o['id'] for o in selected['bundle']['offers'] if o['active']}
                    choice=next(c for c in rec['choices']+rec['rejected'] if set(c['offer_ids']).issubset(scoped_offers));quantity=slots.get('quantity',{}).get('value',1)
                    body={'expected_version':result['version'],'recommendation_id':rec['id'],'choice_id':choice['id'],
                        'quantities':{oid:quantity for oid in choice['offer_ids']},**selected['scenario']['quote_preset'],'allow_synthetic_fixture':True}
                    r=self.client.post(self.base+'/quotes',headers=self.headers,json=body);self.assertEqual(r.status_code,200,r.text)
                    q=r.json()['quote']
                    actual={key:q[key] for key in ('status','subtotal_vnd','shipping_vnd','discount_vnd','other_charges_vnd','payable_vnd')}
                    self.assertEqual(actual,{key:expected[key] for key in actual})
                    if expected['required_reason']:self.assertIn(expected['required_reason'],q['reasons'])
                    row.update(expected_independent=expected,quote_actual=actual)
                outcomes.append(row)
        self.assertEqual(len(outcomes),32)
        if os.getenv('PROMOTION_SCENARIO_EVIDENCE'):
            Path(os.environ['PROMOTION_SCENARIO_EVIDENCE']).write_text(json.dumps({'passed':True,'native_consultation_count':32,
                'quote_count':sum('quote_actual' in r for r in outcomes),'human_review':'pending','cases':outcomes},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

    def test_care_inputs_keep_roles_historical_policy_and_unknown_contact(self):
        self.load('draft_not_promise');wf=self.store.get(self.wid)['workflow'];conv=next(c for c in wf['conversations'] if c['id']==self.cid)
        self.assertEqual(conv['messages'][-1]['role'],'assistant_draft')
        order=next(o for o in wf['orders'] if o['id']==conv['order_id']);self.assertEqual(order['policy_id'],'returns_v1');self.assertEqual(order['kind'],'historical_synthetic')
        self.assertIsNone(order['quote_id']);self.assertIsNone(order['payable_vnd']);self.assertEqual(wf['cases'],[])
        r=self.client.get(self.base);self.assertEqual(r.status_code,404)
        self.assertTrue(any(c['can_contact']['value'] is False for c in wf['customers']))
        self.assertTrue(any(c['can_contact']['value'] is None for c in wf['customers']))

    def test_scenario_import_replays_and_different_scenarios_create_isolated_workspaces(self):
        self.load('member_no');first=self.wid;before=self.store.get(first);selected=self.selected
        r=self.client.post('/api/sales/imports/scenario_member_no',headers=self.headers,json={'name':selected['scenario']['title'],'bundle':selected['bundle'],'preview_digest':preview(selected['bundle'])['digest']})
        self.assertEqual(r.status_code,200,r.text);self.assertTrue(r.json()['replayed']);self.assertEqual(self.store.get(first),before)
        first_headers=self.headers;self.load('member_unknown');self.assertNotEqual(first,self.wid)
        self.assertEqual(self.client.get(self.base,headers=first_headers).status_code,404)


if __name__=='__main__':unittest.main()
