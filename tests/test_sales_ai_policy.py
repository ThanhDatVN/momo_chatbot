"""Full policy sources, availability boundaries and previews that never grant eligibility."""
from copy import deepcopy
from datetime import datetime,timedelta,timezone
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from app.main import create_app
from app.sales.ai_context import build_context,validate_answer,AIError
from app.sales.policy_review import requested_topics
from app.storage.sqlite import SQLiteStore
from ai_fixtures import LocalAIFake
from policy_fixtures import setup_policy_case,CONDITIONAL


class PolicyIntentTests(unittest.TestCase):
    def test_policy_questions_cover_topics_and_budget_corrections_do_not(self):
        for text,expected in [('Đổi trả được không?',['returns']),('Bảo hành thế nào?',['warranty']),
            ('Phí ship bao nhiêu?',['shipping']),('Chính sách đổi trả và bảo hành?',['returns','warranty'])]:
            self.assertEqual(requested_topics(text),expected)
        for text in ('Đổi ngân sách thành 100k mỗi món.','Tối đa 200k gồm phí giao.','Không cần hỏi bảo hành, tư vấn ốp nhé?'):
            self.assertEqual(requested_topics(text),[],text)


class PolicyPreviewTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup);self.store=SQLiteStore(Path(temp.name)/'policy.sqlite3')
        self.backend=LocalAIFake();self.client=TestClient(create_app(store=self.store,provider=None,local_ai_backend=self.backend));self.addCleanup(self.client.close)
    def prepare(self,case='conditional',topic='returns'):
        self.wid,self.cid,self.secret,self.detail=setup_policy_case(self.store,case,topic)
        self.headers={'Authorization':'Bearer '+self.secret};self.url='/api/sales/'+self.wid+'/ai/assist/'+self.cid
        return self.store.get(self.wid)
    def snapshot(self):return build_context(self.store.get(self.wid),self.cid)
    def answer(self,snapshot):
        c=snapshot['context']['reply_contract']
        return {'summary':'Khách hỏi chính sách, cần đối chiếu điều kiện.','next_question':c['question'],'reply':c['text'],'citations':['c1'],'suggestions':[]}
    def generate(self):
        r=self.client.post(self.url,headers=self.headers,json={'expected_version':self.store.get(self.wid)['version'],'idempotency_key':'policy_preview'})
        self.assertEqual(r.status_code,200,r.text);return r.json()
    def test_conditions_and_exceptions_are_kept_whole_and_eligibility_stays_unassessed(self):
        doc=self.prepare();snapshot=self.snapshot();review=snapshot['context']['policy_review']
        self.assertEqual(review['eligibility'],'not_assessed');self.assertEqual(review['items'][0]['availability'],'available')
        policy=next(c for c in snapshot['context']['source_cards'] if c['kind']=='policy')
        self.assertEqual(policy['value']['text'],CONDITIONAL);self.assertEqual(policy['value']['version'],1)
        self.assertEqual(snapshot['context']['reply_contract']['mode'],'policy_review')
        answer=validate_answer(self.answer(snapshot),snapshot,doc['workflow'])
        self.assertIn(policy['id'],answer['citations']);self.assertEqual(answer['policy_review']['eligibility'],'not_assessed')
        self.assertEqual(self.store.get(self.wid),doc)
    def test_policy_question_takes_priority_over_unrelated_purchase_question(self):
        self.prepare();self.assertEqual(self.detail['recommendation']['question']['field'],'product_type')
        result=self.generate();self.assertEqual(result['state'],'complete')
        self.assertEqual(result['run']['reply_basis'],'policy_review');self.assertEqual(result['run']['next_question'],'')
        self.assertNotIn('Bạn đang cần sạc',result['run']['reply'])
    def test_model_cannot_replace_review_reply_with_an_eligibility_promise(self):
        self.prepare();self.backend.reply='Bạn đủ điều kiện đổi trả miễn phí, shop xác nhận áp dụng.'
        before=self.store.get(self.wid);result=self.generate()
        self.assertEqual((result['state'],result['error']),('failed','ai_question_contract_mismatch'));self.assertEqual(before,self.store.get(self.wid))
    def test_model_cannot_supply_eligibility_or_new_need_on_policy_question(self):
        doc=self.prepare();snapshot=self.snapshot();raw=self.answer(snapshot)
        with self.assertRaises(ValueError):validate_answer(raw|{'policy_review':{'eligibility':'eligible'}},snapshot,doc['workflow'])
        raw['suggestions']=[{'field':'budget_vnd','value':100000,'status':'known','constraint':'hard','message_id':'policy_question','quote':snapshot['messages'][-1]['text']}]
        with self.assertRaisesRegex(AIError,'ai_policy_suggestion_not_allowed'):validate_answer(raw,snapshot,doc['workflow'])
    def test_pending_expired_future_and_missing_sources_are_not_shown_as_approved(self):
        for case,reason in [('pending','not_approved'),('expired','expired'),('future','not_yet_effective')]:
            with self.subTest(case=case):
                doc=self.prepare(case);snapshot=self.snapshot();review=snapshot['context']['policy_review']['items'][0]
                self.assertEqual(review['availability'],'unavailable');self.assertIn(reason,review['reasons'])
                self.assertFalse([c for c in snapshot['context']['source_cards'] if c['kind']=='policy'])
                self.assertNotIn(CONDITIONAL,json.dumps(snapshot['prompt'],ensure_ascii=False))
                self.assertEqual(snapshot['context']['reply_contract']['mode'],'policy_unavailable')
        doc=self.prepare('missing');doc['workflow']['policies']=[p for p in doc['workflow']['policies'] if p['topic']!='returns']
        snapshot=build_context(doc,self.cid);self.assertIn('missing',snapshot['context']['policy_review']['items'][0]['reasons'])
    def test_irrelevant_policy_text_does_not_enter_requested_policy_context(self):
        doc=self.prepare();other=next(p for p in doc['workflow']['policies'] if p['topic']=='warranty')
        other['review']['status']='approved';other['text']='UNRELATED_POLICY_SENTINEL'
        snapshot=build_context(doc,self.cid);self.assertNotIn('UNRELATED_POLICY_SENTINEL',json.dumps(snapshot['prompt']))
    def test_multiple_active_sources_are_all_visible_without_picking_one_version(self):
        self.prepare('multiple');snapshot=self.snapshot();item=snapshot['context']['policy_review']['items'][0]
        self.assertTrue(item['multiple_active']);self.assertEqual(len(item['source_cards']),2)
        texts=[c['value']['text'] for c in snapshot['context']['source_cards'] if c['kind']=='policy']
        self.assertIn(CONDITIONAL,texts);self.assertTrue(any('3 ngày' in text for text in texts))
    def test_oversized_policy_is_omitted_whole_and_marks_context_incomplete(self):
        self.prepare('oversized');snapshot=self.snapshot();item=snapshot['context']['policy_review']['items'][0]
        self.assertEqual((item['availability'],item['omitted_count']),('incomplete',1));self.assertIn('not_in_context',item['reasons'])
        self.assertFalse([c for c in snapshot['context']['source_cards'] if c['kind']=='policy'])
        self.assertEqual(snapshot['context']['reply_contract']['mode'],'policy_unavailable')
    def test_policy_source_count_limit_is_explicit_and_citations_stay_bounded(self):
        doc=self.prepare();policy=next(p for p in doc['workflow']['policies'] if p['topic']=='returns')
        for i in range(6):
            p=deepcopy(policy);p['id']='additional_'+str(i);p['text']='Điều kiện ngắn '+str(i);doc['workflow']['policies'].append(p)
        snapshot=build_context(doc,self.cid);item=snapshot['context']['policy_review']['items'][0]
        self.assertGreater(item['omitted_count'],0);self.assertLessEqual(len(item['source_cards']),6)
        answer=validate_answer(self.answer(snapshot),snapshot,doc['workflow']);self.assertLessEqual(len(answer['citations']),8)
        self.assertTrue(set(item['source_cards'])<=set(answer['citations']))
    def test_future_effectivity_and_expiry_bound_draft_ttl(self):
        doc=self.prepare('future');policy=next(p for p in doc['workflow']['policies'] if p['topic']=='returns')
        boundary=datetime.now(timezone.utc)+timedelta(seconds=90);policy['effective_from']=boundary.isoformat()
        snapshot=build_context(doc,self.cid);self.assertEqual(datetime.fromisoformat(snapshot['valid_until']),boundary)
        policy['effective_from']=(boundary-timedelta(days=1)).isoformat();policy['effective_to']=boundary.isoformat()
        snapshot=build_context(doc,self.cid);self.assertEqual(datetime.fromisoformat(snapshot['valid_until']),boundary)
    def test_expired_saved_preview_is_stale_without_changing_receipt(self):
        doc=self.prepare('future');boundary=datetime.now(timezone.utc)+timedelta(seconds=90)
        next(p for p in doc['workflow']['policies'] if p['topic']=='returns')['effective_from']=boundary.isoformat()
        self.store.put(self.wid,doc,expected_version=doc['version']);first=self.generate();self.assertEqual(first['state'],'complete')
        self.assertEqual(first['run']['reply_basis'],'policy_unavailable')
        self.assertEqual(datetime.fromisoformat(first['run']['valid_until']),boundary)
        with patch('app.sales.ai_service.utc',return_value=boundary+timedelta(seconds=1)):
            later=self.client.get(self.url,headers=self.headers).json()
        self.assertTrue(later['stale']);self.assertEqual(later['run'],first['run'])
    def test_policy_edit_marks_preview_stale_and_preserves_old_full_source(self):
        self.prepare();first=self.generate();doc=self.store.get(self.wid)
        policy=next(p for p in doc['workflow']['policies'] if p['topic']=='returns');policy['text']='Nguồn được sửa sau đó.';policy['version']+=1
        self.store.put(self.wid,doc,expected_version=doc['version']);later=self.client.get(self.url,headers=self.headers).json()
        self.assertTrue(later['stale']);self.assertEqual(first['run'],later['run'])
        self.assertIn(CONDITIONAL,[c['value']['text'] for c in later['run']['source_cards'] if c['kind']=='policy'])
    def test_stopped_customer_does_not_get_a_policy_followup(self):
        doc=self.prepare();profile=next(p for p in doc['workflow']['profiles'] if p['conversation_id']==self.cid)
        profile['slots']['stopped']={'value':True,'status':'known','constraint':'context'}
        snapshot=build_context(doc,self.cid);self.assertNotIn('policy_review',snapshot['context'])
        self.assertEqual(snapshot['context']['reply_contract']['mode'],'stopped')


if __name__=='__main__':unittest.main()
