"""Quality contracts keep source semantics independent of model-generated offsets and prose."""
import asyncio
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from app.extraction.models import ExtractionError
from app.extraction.providers import Completion
from app.sales.ai_context import AIError,build_context,reply_contract,validate_answer
from app.sales.data_adapter import starter_bundle
from app.sales.importer import commit,preview
from app.sales.need_local import request,validate,unique_object
from app.sales.need_proposal import NeedProposalClient
from app.sales.need_rules import extract
from app.storage.sqlite import SQLiteStore


class LocalNeedFake:
    provider='test_double';model='local_need_fixture';model_result=False;local_only=True
    def __init__(self):self.calls=[];self.invalid=False
    def fingerprint(self):return {'fixture':'local-need-quality'}
    def price(self,i,o):return 0
    async def complete(self,messages,**kwargs):
        self.calls.append((messages,kwargs));payload=json.loads(messages[-1]['content'])
        output={'message_id':'forged' if self.invalid else payload['message']['id'],'updates':{u['field']:{k:u[k] for k in ('value','status')} for u in payload['grounded_candidates']}}
        return Completion(json.dumps(output),50,60)


class LocalNeedQualityTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.store=SQLiteStore(Path(temp.name)/'needs.sqlite3');bundle=starter_bundle()
        result=commit(self.store,bundle,name='Invented quality fixture',import_key='quality',token='quality_fixture_secret_'*3,preview_digest=preview(bundle)['digest'])
        self.workflow=self.store.get(result['workspace_id'])['workflow']
    def conversation(self,text):return {'messages':[{'id':'latest','role':'customer','text':text,'confirmed_updates':{}}]}
    def proposal(self,conv,updates):return {'message_id':conv['messages'][-1]['id'],'updates':{u['field']:{k:u[k] for k in ('value','status')} for u in updates}}
    def test_whole_unicode_source_and_server_derived_constraints(self):
        conv=self.conversation('😀 Mình dùng thiết bị mẫu C, tối đa 100k mỗi món.')
        raw=self.proposal(conv,[{'field':'device_id','value':'device_c','status':'known'},
            {'field':'budget_vnd','value':100000,'status':'known'}])
        accepted,pending=validate(raw,conv,self.workflow)
        self.assertFalse(pending);self.assertEqual(accepted[1]['constraint'],'hard')
        self.assertEqual(accepted[0]['evidence'],[{'message_id':'latest','start':0,'end':len(conv['messages'][0]['text'])}])
        self.assertFalse(accepted[0]['correction'])
    def test_price_and_negation_cannot_gain_authority_through_local_proposal(self):
        conv=self.conversation('Củ sạc giá 350k nhưng tôi chỉ chi tối đa 100k mỗi món, không cần sạc nhanh.')
        accepted,pending=validate(self.proposal(conv,[{'field':'budget_vnd','value':350000,'status':'known'},
            {'field':'use_case','value':'fast_charging','status':'known'}]),conv,self.workflow)
        self.assertFalse(accepted);self.assertEqual(pending,['budget_vnd','use_case'])
        accepted,pending=validate(self.proposal(conv,[{'field':'budget_vnd','value':100000,'status':'known'}]),conv,self.workflow)
        self.assertFalse(pending);self.assertEqual(accepted[0]['value'],100000)
        _,schema=request(conv,self.workflow,None)
        case=schema['properties']['updates']['properties']['use_case']
        self.assertEqual(case['properties']['value']['enum'],[None]);self.assertEqual(case['properties']['status']['enum'],['conflict'])
    def test_ambiguous_device_cannot_be_chosen_by_model(self):
        conv=self.conversation('Thiết bị mẫu C và thiết bị mẫu L.')
        accepted,pending=validate(self.proposal(conv,[{'field':'device_id','value':'device_c','status':'known'}]),conv,self.workflow)
        self.assertFalse(accepted);self.assertEqual(pending,['device_id'])
    def test_semantic_word_amount_remains_pending_until_seller_confirmation(self):
        conv=self.conversation('Tầm hai xị, càng bé càng dễ cất túi.')
        accepted,pending=validate(self.proposal(conv,[{'field':'budget_vnd','value':200000,'status':'known'}]),conv,self.workflow)
        self.assertFalse(accepted);self.assertEqual(pending,['budget_vnd'])
    def test_conflict_question_does_not_offer_a_function_customer_just_declined(self):
        from app.sales.need_rules import rebuild
        from app.sales.recommendations import recommend
        conv=self.conversation('Không cần sạc nhanh.');conv['id']='negation_case'
        result=recommend(self.workflow,{'slots':rebuild(conv,self.workflow)},conv)
        self.assertEqual(result['question']['field'],'use_case');self.assertNotIn('sạc nhanh',result['question']['text'])
    def test_forged_source_duplicate_field_and_wrong_types_are_rejected(self):
        conv=self.conversation('Thiết bị mẫu C.');update={'field':'device_id','value':'device_c','status':'known'}
        for raw in (self.proposal(conv,[update])|{'message_id':'other'},
            self.proposal(conv,[{'field':'budget_vnd','value':True,'status':'known'}])):
            with self.assertRaises(ValueError):validate(raw,conv,self.workflow)
        with self.assertRaises(ValueError):json.loads('{"updates":{"device_id":{},"device_id":{}}}',object_pairs_hook=unique_object)
    def test_local_client_uses_typed_schema_cache_and_no_other_message_or_contacts(self):
        conv=self.conversation('Mình dùng thiết bị mẫu C.')
        conv['messages'].insert(0,{'id':'draft','role':'assistant_draft','text':'PRIVATE_DRAFT_SENTINEL'})
        self.workflow['customers'][0]['phone']='PRIVATE_CONTACT_SENTINEL'
        backend=LocalNeedFake();client=NeedProposalClient(self.store,backend)
        first=asyncio.run(client.propose(conv,self.workflow,None));second=asyncio.run(client.propose(conv,self.workflow,None))
        self.assertEqual(first['mode'],'test_double');self.assertFalse(first['pending_fields']);self.assertEqual(len(first['calls']),1)
        self.assertEqual(second['updates'],first['updates']);self.assertEqual(second['calls'],[]);self.assertEqual(len(backend.calls),1)
        messages,kwargs=backend.calls[0];self.assertNotIn('PRIVATE_',json.dumps(messages));self.assertIn('schema',kwargs)
        self.assertEqual(kwargs['schema']['properties']['message_id']['enum'],['latest'])
    def test_invalid_local_proposal_has_one_call_and_failed_receipt(self):
        backend=LocalNeedFake();backend.invalid=True;client=NeedProposalClient(self.store,backend)
        with self.assertRaises(ExtractionError) as failure:asyncio.run(client.propose(self.conversation('Máy mẫu C.'),self.workflow,None))
        self.assertEqual(failure.exception.code,'invalid_need_proposal');self.assertEqual(len(backend.calls),1)
        self.assertEqual(len(failure.exception.calls),1)


class DraftQuestionQualityTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        store=SQLiteStore(Path(temp.name)/'draft.sqlite3');bundle=starter_bundle()
        result=commit(store,bundle,name='Invented draft fixture',import_key='draft_quality',token='draft_quality_fixture_'*3,preview_digest=preview(bundle)['digest'])
        self.doc=store.get(result['workspace_id']);wf=self.doc['workflow']
        self.cid='quality_conversation';wf['conversations'].append({'id':self.cid,'source_ids':[],'messages':[
            {'id':'message','role':'customer','text':'Củ sạc giá 350k nhưng chỉ chi tối đa 100k mỗi món.','source_id':wf['sources'][0]['id']} ]})
        # Deliberately no current analysis: asking for analysis is authoritative too.
        self.snapshot=build_context(self.doc,self.cid)
    def answer(self):
        contract=self.snapshot['context']['reply_contract']
        return {'summary':'Khách cần làm rõ nhu cầu.','next_question':contract['question'],'reply':contract['text'],
            'citations':['c1'],'suggestions':[]}
    def test_analysis_required_question_is_bound_in_schema_and_saved_with_its_source(self):
        answer=validate_answer(self.answer(),self.snapshot,self.doc['workflow'])
        contract=self.snapshot['context']['reply_contract']
        self.assertEqual(answer['reply_basis'],'clarification');self.assertIn(contract['source_card'],answer['citations'])
        self.assertEqual(self.snapshot['schema']['properties']['reply']['enum'],[contract['text']])
    def test_model_cannot_replace_checked_question_with_a_different_question(self):
        raw=self.answer();raw['reply']='Bạn muốn mua ngay không?'
        with self.assertRaisesRegex(AIError,'ai_question_contract_mismatch'):validate_answer(raw,self.snapshot,self.doc['workflow'])
    def test_checked_quote_amounts_are_formatted_by_code_and_cited(self):
        cards=[{'id':'decision','kind':'decision','value':{'state':'ready_for_quote','question':None}},
            {'id':'quote','kind':'quote','value':{'subtotal_vnd':200000,'shipping_vnd':30000,
                'discount_vnd':10000,'other_charges_vnd':0,'payable_vnd':220000}}]
        contract=reply_contract(cards)
        self.assertEqual(contract['mode'],'quote_review');self.assertEqual(contract['source_card'],'quote')
        self.assertIn('tổng 220.000 đ',contract['text']);self.assertIn('phí giao 30.000 đ',contract['text'])
    def test_checked_selection_does_not_ask_about_unrelated_functions_or_claim_price(self):
        contract=reply_contract([{'id':'decision','kind':'decision','value':{'state':'ready_for_quote','question':None}},
            {'id':'offer','kind':'offer','value':{'name':'Ốp cho thiết bị C'}}])
        self.assertEqual(contract['mode'],'selection_review');self.assertEqual(contract['question'],'')
        self.assertNotIn('sạc',contract['text']);self.assertNotIn('giá 20',contract['text'])
    def test_free_model_draft_leaves_money_to_quote_workflow_and_does_not_invent_questions(self):
        self.snapshot['context']['reply_contract']={'mode':'model_draft'};self.snapshot['money']=[20000]
        raw={'summary':'Khách cần ốp.','next_question':'','reply':'Giá 20k.','citations':['c1'],'suggestions':[]}
        with self.assertRaisesRegex(AIError,'ai_money_requires_quote_workflow'):validate_answer(raw,self.snapshot,self.doc['workflow'])
        raw.update(reply='Shop có lựa chọn để bạn tham khảo và kiểm tra dữ kiện.',next_question='Bạn muốn sạc nhanh không?')
        with self.assertRaisesRegex(AIError,'ai_question_contract_mismatch'):validate_answer(raw,self.snapshot,self.doc['workflow'])
        raw.update(reply='Hàng có sẵn 8 món.',next_question='')
        with self.assertRaisesRegex(AIError,'ai_numbers_require_quote_workflow'):validate_answer(raw,self.snapshot,self.doc['workflow'])
    def test_repeated_known_suggestion_is_not_presented_as_a_new_need(self):
        self.snapshot['context']['source_cards'].append({'id':'profile','kind':'profile','value':{
            'budget_vnd':{'value':100000,'status':'known','constraint':'hard'}}})
        raw=self.answer();raw['suggestions']=[{'field':'budget_vnd','value':100000,'status':'known','constraint':'hard',
            'message_id':'message','quote':self.snapshot['messages'][-1]['text']}]
        self.assertEqual(validate_answer(raw,self.snapshot,self.doc['workflow'])['suggestions'],[])
    def test_stopped_customer_has_no_sales_question_or_suggestion(self):
        self.doc['workflow']['profiles'].append({'id':'p','conversation_id':self.cid,'source_ids':[],
            'slots':{'stopped':{'value':True,'status':'known','constraint':'context'}}})
        self.snapshot=build_context(self.doc,self.cid);answer=validate_answer(self.answer(),self.snapshot,self.doc['workflow'])
        self.assertEqual(answer['reply_basis'],'stopped');self.assertEqual(answer['next_question'],'')
        self.assertEqual(self.snapshot['schema']['properties']['suggestions']['maxItems'],0)


if __name__=='__main__':unittest.main()
