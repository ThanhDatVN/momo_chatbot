"""R1: independently stated language expectations and real quote API outcomes."""
import json
from copy import deepcopy
from pathlib import Path
import tempfile
import unicodedata
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from app.main import create_app
from app.sales.data_adapter import starter_bundle
from app.sales.importer import commit, preview
from app.sales.need_rules import extract
from app.sales.need_proposal import validate_proposal
from app.storage.sqlite import SQLiteStore

BUDGET_TEXT = ('Mình thấy bộ 350k nhưng ngân sách tối đa 100k cả ship. '
               'Cần sạc cho thiết bị mẫu C, đã có cáp C-C, giao vùng A.')


class LanguagePhraseTests(unittest.TestCase):
    def setUp(self):
        self.wf = starter_bundle()

    def parse(self, text, last=None):
        message = {'id': 'language_message', 'role': 'customer', 'text': text}
        return {u['field']: u for u in extract(message, self.wf, last)}

    def test_budget_binds_to_customer_limit_not_first_product_price(self):
        examples = [
            (BUDGET_TEXT, 100000),
            ('Giá bộ này 350k; tối đa 100k cả ship nhé.', 100000),
            ('Ngân sách 100k, mẫu 350k thì quá cao.', 100000),
            ('Mẫu 350k, ngân sách tối đa 100.000đ cả ship.', 100000),
            ('Phi ship 20k. Ngan sach toi da 100k ca ship.', 100000),
            ('Tối đa 100k gồm phí giao.', 100000),
        ]
        for text, expected in examples:
            with self.subTest(text=text):
                slot = self.parse(text)['budget_vnd']
                self.assertEqual((slot['value'], slot['status'], slot['constraint']), (expected, 'known', 'hard'))
                evidence = slot['evidence'][0]
                self.assertNotIn('350', text[evidence['start']:evidence['end']])

    def test_ambiguous_unparsed_and_negative_budgets_remain_hard_unresolved(self):
        for text in ('Ngân sách 100k hoặc 350k cả ship.', 'Ngân sách 100-350k cả ship.',
                     'Ngân sách tối đa một xị cả ship.', 'Ngân sách -100k.',
                     'Ngân sách 100k; ngân sách 350k.', 'Ngân sách 350k, hoặc 100k.',
                     'Ngân sách 350k, nhưng chỉ còn 100k.', 'Shop nói "ngân sách 350k", tôi chỉ có 100k.',
                     'Không phải ngân sách 350k.', 'Ngân sách không dưới 100k.', 'Ngân sách tối thiểu 100k.'):
            with self.subTest(text=text):
                slot = self.parse(text)['budget_vnd']
                self.assertEqual((slot['value'], slot['status'], slot['constraint']), (None, 'conflict', 'hard'))

    def test_numbers_scopes_zero_preferences_and_unicode_offsets(self):
        for spelling, expected in [('350.000đ',350000), ('350 000 VND',350000),
                                   ('1.200.000 đồng',1200000), ('0,35 triệu',350000), ('0k',0)]:
            text = unicodedata.normalize('NFD', '🙂 Mẫu giá 900k, ngân sách tối đa ' + spelling + ' mỗi món.')
            slot = self.parse(text)['budget_vnd']; evidence = slot['evidence'][0]
            self.assertEqual(slot['value'], expected)
            quoted = unicodedata.normalize('NFC', text[evidence['start']:evidence['end']])
            self.assertTrue(quoted.startswith('ngân sách tối đa '), quoted)
        self.assertEqual(self.parse('Khoảng 100k mỗi món.')['budget_vnd']['constraint'], 'preference')
        self.assertEqual(self.parse('Dưới 100k cả ship.')['budget_comparison']['value'], 'lt')
        self.assertNotIn('budget_vnd', self.parse('Phí ship tối đa 20k.'))
        self.assertNotIn('budget_vnd', self.parse('Mẫu này giá 350k.'))

    def test_short_answer_only_uses_money_when_budget_was_asked(self):
        self.assertNotIn('budget_vnd', self.parse('100k cả ship'))
        self.assertEqual(self.parse('100k cả ship', 'budget_vnd')['budget_vnd']['value'], 100000)
        self.assertEqual(self.parse('Ngân sách chưa biết.')['budget_vnd']['status'], 'unknown')

    def test_negated_function_never_becomes_positive_requirement(self):
        for text, expected in [
            ('Mình không cần sạc nhanh, chỉ sạc cơ bản.', 'basic_charging'),
            ('Không cần sạc cơ bản, cần sạc nhanh.', 'fast_charging'),
            ('Khong can sac nhanh nhung can xuat hinh.', 'video'),
            ('Sạc nhanh thì không cần, chỉ sạc cơ bản.', 'basic_charging'),
        ]:
            self.assertEqual(self.parse(text)['use_case']['value'], expected, text)
        for text in ('Không cần sạc nhanh.', 'Cần sạc nhanh và xuất hình.'):
            self.assertEqual(self.parse(text)['use_case']['status'], 'conflict', text)

    def test_model_evidence_cannot_crop_away_budget_context_or_negation(self):
        for text, phrase, field, value in [
            (BUDGET_TEXT, '350k', 'budget_vnd', 350000),
            ('Ngân sách 100k hoặc 350k.', 'Ngân sách 100k', 'budget_vnd', 100000),
            ('Không cần sạc nhanh, chỉ sạc cơ bản.', 'sạc nhanh', 'use_case', 'fast_charging'),
        ]:
            start = text.index(phrase)
            raw = {'updates': [{'field': field, 'value': value, 'status': 'known', 'constraint': 'hard',
                'correction': False, 'evidence': [{'message_id': 'm', 'start': start, 'end': start + len(phrase)}]}]}
            accepted, pending = validate_proposal(raw, {'messages': [{'id':'m','role':'customer','text':text}]}, self.wf)
            self.assertEqual(accepted, []); self.assertEqual(pending, [field])
        message = {'id':'m','role':'customer','text':BUDGET_TEXT}
        budget = next(u for u in extract(message, self.wf) if u['field']=='budget_vnd')
        accepted, pending = validate_proposal({'updates':[budget]}, {'messages':[message]}, self.wf)
        self.assertEqual(accepted, [budget]); self.assertFalse(pending)


class LanguageWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.store = SQLiteStore(Path(self.temp.name)/'language.sqlite3')
        self.token = 'disposable_language_test_secret_123456'
        bundle = starter_bundle()
        result = commit(self.store, bundle, name='R1 language fixture', import_key='r1', token=self.token,
                        preview_digest=preview(bundle)['digest'])
        self.wid = result['workspace_id']; self.cid = None
        self.app = create_app(store=self.store, provider=None)
        self.client = TestClient(self.app); self.addCleanup(self.client.close)
        self.headers = {'Authorization':'Bearer '+self.token}
        self.root = '/api/sales/'+self.wid+'/consult'
        self.n = 0

    def turn(self, text):
        self.n += 1
        body = {'text':text, 'role':'customer', 'mode':'rules', 'message_id':'language_'+str(self.n),
                'expected_version':self.store.get(self.wid)['version']}
        if not self.cid: body['customer_id']='customer_demo_1'
        response = self.client.post(self.root+('/'+self.cid+'/messages' if self.cid else ''), headers=self.headers, json=body)
        self.assertEqual(response.status_code, 200, response.text[:1000])
        self.detail = response.json(); self.cid = self.detail['conversation']['id']
        return self.detail

    def quote(self):
        rec=self.detail['recommendation']; choice=rec['choices'][0]
        response=self.client.post(self.root+'/'+self.cid+'/quotes',headers=self.headers,json={
            'expected_version':self.store.get(self.wid)['version'], 'recommendation_id':rec['id'],
            'choice_id':choice['id'], 'quantities':{oid:1 for oid in choice['offer_ids']},
            'shipping_zone_id':'zone_a', 'promotion_id':None, 'context':{}, 'allow_synthetic_fixture':True})
        self.assertEqual(response.status_code,200,response.text[:1000])
        return response.json()['quote']

    def confirm(self, quote):
        return self.client.post(self.root+'/'+self.cid+'/quotes/'+quote['id']+'/confirm',headers=self.headers,json={
            'expected_version':self.store.get(self.wid)['version'], 'quote_version':quote['version'],
            'idempotency_key':'r1_confirm_'+quote['id'], 'acknowledged_snapshot_hash':quote['snapshot_hash']})

    def test_reproduced_over_budget_quote_cannot_be_confirmed(self):
        self.turn(BUDGET_TEXT)
        self.assertEqual(self.detail['profile']['slots']['budget_vnd']['value'],100000)
        quote=self.quote()
        self.assertEqual(quote['status'],'blocked');self.assertIn('hard_budget_exceeded',quote['reasons'])
        before=deepcopy(self.store.get(self.wid))
        self.assertEqual(self.confirm(quote).status_code,422)
        self.assertEqual(self.store.get(self.wid),before)

    def test_ambiguous_turn_blocks_old_quote_and_explicit_answer_recovers(self):
        self.turn(BUDGET_TEXT.replace('100k','350k')); old=self.quote()
        self.turn('Đổi ngân sách thành 100k hoặc 350k cả ship.')
        self.assertEqual(self.detail['recommendation']['question']['field'],'budget_vnd')
        changed=self.confirm(old)
        self.assertEqual(changed.status_code,409)
        self.assertNotEqual(changed.json()['quote']['status'],'ready_for_draft')
        self.assertEqual(self.confirm(changed.json()['quote']).status_code,422)
        self.turn('100k cả ship')
        self.assertEqual(self.detail['profile']['slots']['budget_vnd']['value'],100000)
        self.assertIn('hard_budget_exceeded',self.quote()['reasons'])

    def test_negation_results_in_basic_charging_choices_with_source(self):
        self.turn(BUDGET_TEXT.replace('100k','350k')+' Không cần sạc nhanh, chỉ sạc cơ bản.')
        self.assertEqual(self.detail['profile']['slots']['use_case']['value'],'basic_charging')
        self.assertEqual(self.quote()['status'],'ready_for_draft')

    def old_bad_quote(self, *, persisted_model=False):
        self.turn(BUDGET_TEXT)
        data=self.store.get(self.wid); profile=data['workflow']['profiles'][-1]
        profile['slots']['budget_vnd']['value']=350000
        if persisted_model:
            conv=next(c for c in data['workflow']['conversations'] if c['id']==self.cid)
            conv['messages'][-1]['proposal_updates']=extract(conv['messages'][-1],data['workflow'])
            next(u for u in conv['messages'][-1]['proposal_updates'] if u['field']=='budget_vnd')['value']=350000
        self.store.put(self.wid,data,expected_version=data['version'])
        # Only fixture creation bypasses the new guard to represent an already
        # saved pre-R1 quote. All assertions below exercise the real guard.
        with patch('app.sales.quotes.pending_message_ids',return_value=[]):
            quote=self.quote()
        self.assertEqual(quote['status'],'ready_for_draft')
        return quote

    def test_pre_upgrade_wrong_profile_is_blocked_read_only_and_repaired_after_restart(self):
        old=self.old_bad_quote(persisted_model=True)
        before=deepcopy(self.store.get(self.wid))
        view=self.client.get(self.root+'/'+self.cid,headers=self.headers).json()
        self.assertTrue(view['analysis_pending']);self.assertTrue(view['recommendation']['stale'])
        self.assertEqual(self.confirm(old).status_code,409)
        self.assertEqual(self.store.get(self.wid),before)
        with TestClient(create_app(store=SQLiteStore(self.store.path),provider=None)) as restarted:
            result=restarted.post(self.root+'/'+self.cid+'/analyze',headers=self.headers,
                json={'expected_version':before['version'],'mode':'rules'})
        self.assertEqual(result.status_code,200,result.text[:1000])
        self.assertFalse(result.json()['analysis_pending'])
        self.assertEqual(result.json()['profile']['slots']['budget_vnd']['value'],100000)
        fresh=self.confirm(old).json()['quote']
        self.assertEqual(fresh['status'],'blocked');self.assertEqual(self.confirm(fresh).status_code,422)

    def test_previously_confirmed_order_replay_keeps_immutable_snapshot(self):
        old=self.old_bad_quote()
        with patch('app.sales.quotes.pending_message_ids',return_value=[]):
            first=self.confirm(old)
        self.assertEqual(first.status_code,200,first.text[:1000])
        replay=self.confirm(old)
        self.assertEqual(replay.status_code,200)
        self.assertTrue(replay.json()['replayed']);self.assertEqual(replay.json()['order'],first.json()['order'])


if __name__=='__main__':unittest.main()
