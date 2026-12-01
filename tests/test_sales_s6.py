"""S6 scorer, split, packaging-input and budget-gate checks; no real calls."""
from copy import deepcopy
from pathlib import Path
import json,tempfile,unittest
from evaluation.sales_s6 import packet,score,validate_split,ROOT
from evaluation.sales_s6_model import EvaluationLedger,configured
from app.sales.workflow import validate_workflow
from app.storage.sqlite import SQLiteStore
from app.extraction.models import ExtractionError


class S6Tests(unittest.TestCase):
    def cases(self):return json.loads((ROOT/'evaluation/sales-s6/inputs.json').read_text(encoding='utf-8'))
    def test_all_new_inputs_validate_without_reading_expected(self):
        for case in self.cases():self.assertFalse(validate_workflow(packet(case)['workflow_inputs'])[1],case['id'])
    def test_family_split_and_duplicate_guard(self):
        cases=self.cases();validate_split(cases)
        copy=deepcopy(cases);copy[-1]['family']=copy[0]['family']
        with self.assertRaisesRegex(ValueError,'family_overlap'):validate_split(copy)
        copy=deepcopy(cases);copy[-1]['input']=copy[0]['input']
        with self.assertRaisesRegex(ValueError,'duplicate_input'):validate_split(copy)
    def test_unknown_zero_and_bool_are_scored_distinctly(self):
        p=packet(self.cases()[0]);expected={'quote':{'payable_vnd':None}}
        self.assertFalse(score({'orders_created':0,'quote':{'payable_vnd':0}},expected,p)['passed'])
        self.assertFalse(score({'orders_created':False,'quote':{'payable_vnd':None}},expected,p)['passed'])
        self.assertTrue(score({'orders_created':0,'quote':{'payable_vnd':None}},expected,p)['passed'])
    def test_evaluation_budget_preserves_demo_reserve_across_stores(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'ledger.sqlite3';store=SQLiteStore(path)
            store.reserve(provider='test_double',model='not_billed',model_result=False,prompt_hash='prior',maximum_microusd=2900000)
            ledger=EvaluationLedger(store)
            ledger.reserve(provider='test_double',model='not_billed',model_result=False,prompt_hash='eval',maximum_microusd=100000)
            other=EvaluationLedger(SQLiteStore(path))
            with self.assertRaises(ExtractionError):other.reserve(provider='test_double',model='not_billed',model_result=False,prompt_hash='blocked',maximum_microusd=1)
            self.assertEqual(store.budget()['charged_or_reserved_microusd'],3000000)
    def test_reserved_candidates_remain_separate(self):
        self.assertEqual(sum(c['split']=='reserved_unrun' for c in self.cases()),4)
        for case in self.cases():self.assertNotIn('expected',case['input']);self.assertNotIn('labels',case['input'])
