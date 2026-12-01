"""Completeness, diagnostics and no auto-fill when a model bypasses the local grammar."""
import asyncio
import json
from pathlib import Path
import tempfile
import unittest

from fastapi.testclient import TestClient
from app.main import create_app
from app.extraction.providers import Completion
from app.sales.data_adapter import starter_bundle
from app.sales.importer import commit,preview
from app.sales.need_local import request,validate
from app.sales.need_proposal import NeedProposalClient
from app.storage.sqlite import SQLiteStore
from ai_fixtures import LocalAIFake

TEXT='Củ sạc đang xem giá 350k nhưng tôi chỉ chi tối đa 100k mỗi món, không cần sạc nhanh.'


class CounterfactualBackend(LocalAIFake):
    """Intentionally ignores schema rules so server validation remains independently tested."""
    def __init__(self):super().__init__();self.behavior='complete'
    async def complete(self,messages,*,schema=None,**kwargs):
        if 'message_id' not in schema['properties']:return await super().complete(messages,schema=schema,**kwargs)
        self.prompts.append(messages);p=json.loads(messages[-1]['content'])
        updates={u['field']:{k:u[k] for k in ('value','status')} for u in p['grounded_candidates']}
        if self.behavior=='omit':
            for key in ('product_type','use_case'):updates.pop(key,None)
        elif self.behavior=='unsupported':updates['budget_vnd']={'value':350000,'status':'known'}
        elif self.behavior=='private_extra':updates['preference']={'value':'PRIVATE_UNSUPPORTED_SENTINEL','status':'known'}
        raw=json.dumps({'message_id':p['message']['id'],'updates':updates})
        if self.behavior=='duplicate':raw=raw.replace('"updates": {','"updates": {"budget_vnd":{"value":350000,"status":"known"},',1)
        return Completion(raw,90,120)


class StabilityContractTests(unittest.TestCase):
    def setUp(self):
        self.conv={'messages':[{'id':'source','role':'customer','text':TEXT}]};self.wf=starter_bundle()
    def test_source_needs_are_required_as_distinct_keys_including_negated_use_case(self):
        _,schema=request(self.conv,self.wf,None);updates=schema['properties']['updates']
        self.assertEqual(updates['type'],'object');self.assertFalse(updates['additionalProperties'])
        self.assertEqual(set(updates['required']),{'product_type','use_case','budget_vnd','budget_scope','budget_comparison'})
        self.assertEqual(updates['properties']['budget_vnd']['properties']['value']['enum'],[100000])
        self.assertEqual(updates['properties']['use_case']['properties']['status']['enum'],['conflict'])
    def test_empty_source_does_not_invent_required_facts(self):
        conv={'messages':[{'id':'source','role':'customer','text':'Chào shop.'}]}
        _,schema=request(conv,self.wf,None);self.assertEqual(schema['properties']['updates']['required'],[])
        self.assertEqual(validate({'message_id':'source','updates':{}},conv,self.wf),([],[]))
    def test_partial_result_is_not_cached_and_explicit_retry_reaches_backend(self):
        with tempfile.TemporaryDirectory() as temp:
            backend=CounterfactualBackend();backend.behavior='omit';client=NeedProposalClient(SQLiteStore(Path(temp)/'cache.sqlite3'),backend)
            first=asyncio.run(client.propose(self.conv,self.wf,None));self.assertNotIn('product_type',{u['field'] for u in first['updates']})
            backend.behavior='complete';second=asyncio.run(client.propose(self.conv,self.wf,None))
            self.assertIn('product_type',{u['field'] for u in second['updates']});self.assertEqual(len(backend.prompts),2)
            third=asyncio.run(client.propose(self.conv,self.wf,None));self.assertEqual(third['calls'],[]);self.assertEqual(len(backend.prompts),2)
    def test_ambiguous_device_still_cannot_gain_authority_from_required_key(self):
        conv={'messages':[{'id':'source','role':'customer','text':'Thiết bị mẫu C và thiết bị mẫu L.'}]}
        _,schema=request(conv,self.wf,None);self.assertIn('device_id',schema['properties']['updates']['required'])
        accepted,pending=validate({'message_id':'source','updates':{'device_id':{'value':'device_c','status':'known'}}},conv,self.wf)
        self.assertEqual(accepted,[]);self.assertEqual(pending,['device_id'])


class StabilityWorkflowTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup);self.store=SQLiteStore(Path(temp.name)/'workflow.sqlite3')
        bundle=starter_bundle();self.secret='stability_fixture_secret_'*3
        imported=commit(self.store,bundle,name='Invented stability fixture',import_key='stability',token=self.secret,preview_digest=preview(bundle)['digest'])
        self.wid=imported['workspace_id'];self.base='/api/sales/'+self.wid;self.headers={'Authorization':'Bearer '+self.secret}
        self.backend=CounterfactualBackend();self.client=TestClient(create_app(store=self.store,provider=None,local_ai_backend=self.backend));self.addCleanup(self.client.close)
    def turn(self):
        r=self.client.post(self.base+'/consult',headers=self.headers,json={'expected_version':1,'customer_id':'customer_demo_1','message_id':'source','text':TEXT,'mode':'ai'})
        self.assertEqual(r.status_code,200,r.text);return r.json()
    def test_model_missing_fields_falls_back_with_names_and_no_silent_completion(self):
        self.backend.behavior='omit';data=self.turn();rec=data['recommendation']
        self.assertEqual(rec['mode'],'fallback');self.assertEqual(rec['model_error'],'proposal_incomplete')
        self.assertEqual(rec['pending_fields'],['product_type','use_case'])
        self.assertIsNone(data['conversation']['messages'][-1].get('proposal_updates'))
        self.assertEqual(data['profile']['slots']['budget_vnd']['value'],100000)
        self.assertEqual(data['profile']['slots']['use_case']['status'],'conflict');self.assertEqual(len(self.backend.prompts),1)
    def test_unsupported_amount_remains_pending_and_never_becomes_budget(self):
        self.backend.behavior='unsupported';data=self.turn();rec=data['recommendation']
        self.assertEqual((rec['mode'],rec['model_error']),('fallback','proposal_requires_review'))
        self.assertEqual(rec['pending_fields'],['budget_vnd']);self.assertEqual(data['profile']['slots']['budget_vnd']['value'],100000)
    def test_duplicate_json_key_is_rejected_once_before_cache_or_business_acceptance(self):
        self.backend.behavior='duplicate';data=self.turn()
        self.assertEqual(data['recommendation']['model_error'],'invalid_need_proposal');self.assertEqual(len(self.backend.prompts),1)
        self.assertEqual(data['profile']['slots']['budget_vnd']['value'],100000)
    def test_diagnostics_do_not_persist_unsupported_model_values(self):
        self.backend.behavior='private_extra';data=self.turn()
        self.assertEqual(data['recommendation']['pending_fields'],['preference'])
        self.assertNotIn('PRIVATE_UNSUPPORTED_SENTINEL',json.dumps(self.store.get(self.wid)))
    def test_complete_object_keeps_test_double_label_and_exact_canonical_evidence(self):
        data=self.turn();rec=data['recommendation'];self.assertEqual(rec['mode'],'test_double');self.assertEqual(rec['pending_fields'],[])
        updates=data['conversation']['messages'][-1]['proposal_updates']
        budget=next(u for u in updates if u['field']=='budget_vnd');self.assertEqual(budget['value'],100000)
        span=budget['evidence'][0];self.assertEqual(TEXT[span['start']:span['end']],'tối đa 100k')
        self.assertFalse(rec['calls'][0]['model_result'])


if __name__=='__main__':unittest.main()
