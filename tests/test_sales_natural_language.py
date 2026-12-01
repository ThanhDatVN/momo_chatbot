"""Stated Vietnamese phrase expectations, source bounds and real workflow transitions."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unicodedata
import unittest

from fastapi.testclient import TestClient
from app.main import create_app
from app.sales.data_adapter import starter_bundle
from app.sales.importer import commit,preview
from app.sales.need_rules import extract,rebuild
from app.sales.need_proposal import validate_proposal
from app.sales.need_local import request,validate
from app.sales.recommendations import recommend
from app.storage.sqlite import SQLiteStore
from ai_fixtures import LocalAIFake


class NaturalMoneyTests(unittest.TestCase):
    def setUp(self):self.wf=starter_bundle()
    def parse(self,text,last=None):return {u['field']:u for u in extract({'id':'source','role':'customer','text':text},self.wf,last)}
    def test_explicit_word_amounts_and_scopes(self):
        for words,expected in [('một trăm nghìn',100000),('hai trăm ngàn',200000),('hai trăm năm mươi nghìn',250000),
            ('một trăm linh năm nghìn',105000),('một trăm lẻ một ngàn',101000),('bốn mươi lăm nghìn',45000),
            ('hai mươi tư nghìn',24000),('mười nghìn',10000),('ba mươi đồng',30),('không đồng',0)]:
            with self.subTest(words=words):
                slots=self.parse('Ngân sách tối đa '+words+' cả ship.')
                self.assertEqual((slots['budget_vnd']['value'],slots['budget_vnd']['constraint']),(expected,'hard'))
                self.assertEqual(slots['budget_scope']['value'],'including_shipping')
    def test_millions_and_explicit_half_units(self):
        for words,value in [('một triệu rưỡi',1500000),('hai triệu ba trăm nghìn',2300000),
            ('một trăm rưỡi nghìn',150000),('chín trăm chín mươi chín nghìn',999000)]:
            self.assertEqual(self.parse('Tối đa '+words+' mỗi món.')['budget_vnd']['value'],value,words)
    def test_around_eight_and_strict_comparison_do_not_lose_their_meaning(self):
        around=self.parse('Tầm hai trăm ngàn mỗi món.')
        self.assertEqual((around['budget_vnd']['value'],around['budget_vnd']['constraint']),(200000,'preference'))
        eight=self.parse('Ngân sách tám trăm nghìn mỗi món.')
        self.assertEqual((eight['budget_vnd']['value'],eight['budget_vnd']['constraint']),(800000,'hard'))
        self.assertEqual(self.parse('Dưới hai trăm ngàn.')['budget_comparison']['value'],'lt')
        self.assertEqual(self.parse('Không quá hai trăm ngàn.')['budget_vnd']['value'],200000)
    def test_product_price_and_shipping_limit_are_not_customer_budget(self):
        for text in ('Mẫu này giá hai trăm nghìn.','Mẫu này giá tám trăm nghìn.','Phí ship tối đa hai mươi nghìn.'):
            self.assertNotIn('budget_vnd',self.parse(text),text)
        text='Củ sạc giá ba trăm năm mươi nghìn nhưng ngân sách tối đa một trăm nghìn mỗi món.'
        slot=self.parse(text)['budget_vnd'];self.assertEqual(slot['value'],100000)
        evidence=slot['evidence'][0];self.assertNotIn('ba trăm',text[evidence['start']:evidence['end']])
    def test_unsupported_or_ambiguous_word_runs_are_not_partially_accepted(self):
        for text in ('Ngân sách hai xị.','Ngân sách một trăm.', 'Ngân sách một trăm năm nghìn.',
            'Ngân sách một triệu hai.','Ngân sách một triệu hai trăm.', 'Ngân sách một trăm đến hai trăm nghìn.',
            'Ngân sách một trăm nghìn hoặc hai trăm nghìn.','Ngân sách một trăm-hai trăm nghìn.',
            'Ngân sách một triệu 500k.','Ngân sách một tỷ.','Ngân sách -một trăm nghìn.',
            'Ngân sách một triệu nghìn.'):
            with self.subTest(text=text):
                slot=self.parse(text)['budget_vnd'];self.assertEqual((slot['value'],slot['status']),(None,'conflict'))
    def test_negated_quoted_and_minimum_word_amounts_remain_unresolved(self):
        for text in ('Không phải ngân sách hai trăm nghìn.','Ngân sách không dưới hai trăm nghìn.',
            'Ngân sách tối thiểu hai trăm nghìn.','Shop nói “ngân sách hai trăm nghìn”, tôi chỉ có một trăm nghìn.'):
            self.assertEqual(self.parse(text)['budget_vnd']['status'],'conflict',text)
    def test_foreign_currency_is_not_silently_read_as_vnd(self):
        for text in ('Ngân sách hai trăm nghìn USD.','Ngân sách hai trăm nghìn euro.','Ngân sách 200k USD.'):
            self.assertEqual(self.parse(text)['budget_vnd']['status'],'conflict',text)
    def test_short_word_answer_requires_a_prior_budget_question(self):
        self.assertNotIn('budget_vnd',self.parse('Hai trăm nghìn cả ship nhé.'))
        slot=self.parse('Hai trăm nghìn cả ship nhé.','budget_vnd')['budget_vnd']
        self.assertEqual(slot['value'],200000);self.assertTrue(slot['correction'])
    def test_evidence_is_original_unicode_and_model_cannot_crop_the_limit(self):
        text=unicodedata.normalize('NFD','🙂 Mẫu giá ba trăm ngàn, ngân sách tối đa một trăm nghìn cả ship.')
        slot=self.parse(text)['budget_vnd'];span=slot['evidence'][0]
        self.assertEqual(unicodedata.normalize('NFC',text[span['start']:span['end']]),'ngân sách tối đa một trăm nghìn')
        phrase=unicodedata.normalize('NFD','ba trăm ngàn');start=text.index(phrase)
        bad=slot|{'value':300000,'evidence':[{'message_id':'source','start':start,'end':start+len(phrase)}]}
        accepted,pending=validate_proposal({'updates':[bad]},{'messages':[{'id':'source','role':'customer','text':text}]},self.wf)
        self.assertFalse(accepted);self.assertEqual(pending,['budget_vnd'])
    def test_local_schema_and_validation_share_full_source_word_amount(self):
        conv={'messages':[{'id':'source','role':'customer','text':'Ngân sách tối đa hai trăm ngàn mỗi món.'}]}
        _,schema=request(conv,self.wf,None)
        branch=schema['properties']['updates']['properties']['budget_vnd']
        self.assertEqual(branch['properties']['value']['enum'],[200000])
        accepted,pending=validate({'message_id':'source','updates':{'budget_vnd':{'value':200000,'status':'known'}}},conv,self.wf)
        self.assertFalse(pending);self.assertEqual(accepted[0]['constraint'],'hard')


class NaturalPreferenceTests(unittest.TestCase):
    def setUp(self):self.wf=starter_bundle()
    def parse(self,text):return {u['field']:u for u in extract({'id':'pref','role':'customer','text':text},self.wf)}
    def test_positive_pocket_phrases_are_soft_preferences(self):
        for text in ('Ưu tiên dễ bỏ túi.','Càng bé càng dễ cất túi.','Mình thích nhỏ gọn.','Gọn nhẹ để mang đi học.',
            'Không cần sạc nhanh và thích nhỏ gọn.'):
            slot=self.parse(text)['preference'];self.assertEqual((slot['value'],slot['constraint']),('compact','preference'),text)
    def test_declined_compactness_is_not_promoted_to_preference(self):
        for text in ('Không cần nhỏ gọn.','Nhỏ gọn thì không cần.','Không nhất thiết gọn nhẹ, miễn dùng ổn.'):
            slot=self.parse(text)['preference'];self.assertEqual((slot['value'],slot['status']),(None,'unknown'),text)
            span=slot['evidence'][0];self.assertIn('không',text[span['start']:span['end']].lower())
        self.assertEqual(self.parse('Không cần sạc nhanh, ưu tiên dễ bỏ túi.')['preference']['value'],'compact')
    def test_later_negation_removes_old_compact_preference_on_rebuild(self):
        conv={'messages':[{'id':'old','role':'customer','text':'Cần nhỏ gọn.'},
            {'id':'new','role':'customer','text':'Không cần nhỏ gọn nữa.'}]}
        slots=rebuild(conv,self.wf);self.assertEqual(slots['preference']['status'],'unknown')
    def test_quoted_or_questioned_compactness_waits_for_confirmation(self):
        for text in ('Shop nói “nhỏ gọn”, tôi chưa xác định.','Nhỏ gọn?','Nhỏ gọn thì chưa biết.'):
            self.assertEqual(self.parse(text)['preference']['status'],'unknown',text)
    def test_unrelated_seller_confirmed_preference_does_not_claim_compact_match(self):
        conv={'id':'pref_conv','messages':[{'id':'p','role':'customer','text':'Cần ốp cho thiết bị mẫu C.'}]}
        slots=rebuild(conv,self.wf);slots['preference']={'value':'màu đen','status':'known','constraint':'preference','evidence':[]}
        result=recommend(self.wf,{'slots':slots},conv)
        checks=[c for choice in result['choices'] for c in choice['checks'] if c['field']=='preference']
        self.assertTrue(checks);self.assertTrue(all(c['status']=='unknown' and not c['hard'] for c in checks))


class NaturalWorkflowTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup);self.store=SQLiteStore(Path(temp.name)/'natural.sqlite3')
        bundle=starter_bundle();self.secret='natural_fixture_secret_'*3
        imported=commit(self.store,bundle,name='Invented natural language fixture',import_key='natural',token=self.secret,preview_digest=preview(bundle)['digest'])
        self.wid=imported['workspace_id'];self.base='/api/sales/'+self.wid;self.headers={'Authorization':'Bearer '+self.secret}
        self.backend=LocalAIFake();self.app=create_app(store=self.store,provider=None,local_ai_backend=self.backend)
        self.client=TestClient(self.app);self.addCleanup(self.client.close);self.version=1;self.cid=None;self.sequence=0
    def turn(self,text,mode='rules'):
        self.sequence+=1;body={'expected_version':self.version,'message_id':'natural_'+str(self.sequence),'text':text,'mode':mode}
        if self.cid:path=self.base+'/consult/'+self.cid+'/messages'
        else:path=self.base+'/consult';body['customer_id']='customer_demo_1'
        r=self.client.post(path,headers=self.headers,json=body);self.assertEqual(r.status_code,200,r.text)
        result=r.json();self.version=result['version'];self.cid=result['conversation']['id'];return result
    def test_word_budget_and_pocket_preference_use_local_contract_without_fallback(self):
        result=self.turn('Cần ốp cho thiết bị mẫu C, ngân sách tối đa hai trăm ngàn mỗi món, ưu tiên dễ bỏ túi.','ai')
        self.assertEqual(result['recommendation']['mode'],'test_double')
        slots=result['profile']['slots'];self.assertEqual(slots['budget_vnd']['value'],200000);self.assertEqual(slots['preference']['value'],'compact')
        self.assertEqual(slots['preference']['constraint'],'preference');self.assertEqual(len(self.backend.prompts),1)
    def test_word_answer_resolves_budget_conflict_and_retains_history(self):
        first=self.turn('Ngân sách 100k hoặc 300k.');self.assertEqual(first['recommendation']['question']['field'],'budget_vnd')
        second=self.turn('Hai trăm nghìn mỗi món nhé.')
        self.assertEqual(second['profile']['slots']['budget_vnd']['value'],200000)
        self.assertEqual(first['profile']['slots']['budget_vnd']['status'],'conflict');self.assertEqual(len(second['profile_history']),2)
    def test_explicit_word_correction_replaces_budget_and_preview_stays_read_only(self):
        self.turn('Cần ốp cho thiết bị mẫu C, ngân sách tối đa ba trăm ngàn mỗi món.')
        result=self.turn('Đổi ngân sách thành tối đa một trăm nghìn mỗi món.','ai')
        self.assertEqual(result['profile']['slots']['budget_vnd']['value'],100000)
        before=self.store.get(self.wid)
        r=self.client.post(self.base+'/ai/assist/'+self.cid,headers=self.headers,json={'expected_version':self.version,'idempotency_key':'natural_preview'})
        self.assertEqual(r.status_code,200,r.text);self.assertEqual(r.json()['state'],'complete');self.assertEqual(before,self.store.get(self.wid))
    def test_unsupported_slang_asks_for_budget_instead_of_using_product_price(self):
        result=self.turn('Mẫu ba trăm ngàn, ngân sách tối đa một xị mỗi món.')
        self.assertEqual(result['profile']['slots']['budget_vnd']['status'],'conflict')
        self.assertEqual(result['recommendation']['question']['field'],'budget_vnd')
    def test_lower_word_limit_invalidates_quote_and_cannot_confirm_old_amount(self):
        result=self.turn('Cần ốp cho thiết bị mẫu C, ngân sách tối đa hai trăm nghìn mỗi món.')
        rec=result['recommendation'];choice=next(c for c in rec['choices'] if c['classification']=='matched')
        path=self.base+'/consult/'+self.cid+'/quotes'
        created=self.client.post(path,headers=self.headers,json={'expected_version':self.version,'recommendation_id':rec['id'],
            'choice_id':choice['id'],'quantities':{oid:1 for oid in choice['offer_ids']},'shipping_zone_id':'zone_a',
            'promotion_id':None,'context':{},'allow_synthetic_fixture':True})
        self.assertEqual(created.status_code,200,created.text);data=created.json();self.version=data['version'];quote=data['quote']
        self.assertEqual(quote['status'],'ready_for_draft')
        changed=self.turn('Đổi ngân sách thành tối đa mười nghìn mỗi món.')
        self.assertIn(quote['id'],changed['profile']['invalidated_quote_ids'])
        confirm=self.client.post(path+'/'+quote['id']+'/confirm',headers=self.headers,json={'expected_version':self.version,
            'quote_version':quote['version'],'idempotency_key':'word_limit_guard','acknowledged_snapshot_hash':quote['snapshot_hash']})
        self.assertIn(confirm.status_code,{409,422},confirm.text)
        self.assertFalse([o for o in self.store.get(self.wid)['workflow']['orders'] if o.get('kind')=='quote_draft'])


if __name__=='__main__':unittest.main()
