"""Unit fixtures validate scorers; these are never saved as measured model/user results."""
import copy
import json
import tempfile
import unittest
import asyncio
from unittest.mock import patch
from pathlib import Path

from app.extraction.validation import FIELD_PATHS, parse_proposal
from app.schemas import SourceDocument
from evaluation.baselines import prepare_baselines, baseline_messages, score_baseline
from evaluation.common import ROOT, ratio, read_json
from evaluation.engine_eval import score_search, evidence_identity
from evaluation.extraction_eval import score_extractions
from evaluation.reviews import audit_reviews, prepare_review_packet
from evaluation.workflow_eval import score_sessions
from evaluation.model_tasks import run_free_reading
from app.extraction.models import ExtractionError
from tests.extraction_fakes import ScriptedBackend
from tests.extraction_fakes import source_text, proposal
from tests.test_schemas import demo


class EvaluationTests(unittest.TestCase):
    def fixture_observation(self):
        spec = demo("percentage")["reference"] | {"rounding":None}
        source = SourceDocument(id="unit_only",text=source_text(spec),origin="synthetic",url=None,
                                received_at="2026-11-27T00:00:00+07:00")
        fields = proposal([{}, {"content":json.dumps({"source":source.model_dump(mode="json")})}])
        for field in fields["fields"]:
            if field["path"] == "rounding": field["semantic_status"] = "not_stated"
        draft = parse_proposal(json.dumps(fields),source,model_version="unit_fixture_not_a_model",prompt_version="unit")
        # Opt in only to exercise scorer logic. Not a provider receipt/measurement.
        row = {"document_id":source.id,"model_result":True,"draft":draft.model_dump(mode="json")}
        target = {source.id:{"text":source.text,"scope":"supported","spec":spec}}
        return row,target

    def test_missing_measurements_are_not_zero_accuracy(self):
        self.assertIsNone(ratio(0,0)["rate"])
        empty = score_extractions([], {})
        self.assertEqual(empty["field_structural_exact"],ratio(0,0))
        self.assertIsNone(empty["citation_semantic_support"]["rate"])

    def test_scoped_false_pass_distinct_from_global_search_miss(self):
        safe = score_search("determinate_error","inconclusive",valid_witnesses=0,
                            oracle_scope_mismatch=True,oracle_required_unknown=True,complete=True)
        self.assertFalse(safe["scoped_false_pass"])
        missed = score_search("determinate_error","no_mismatch_found_in_scope",valid_witnesses=0,
                              oracle_scope_mismatch=False,oracle_required_unknown=False,complete=True)
        self.assertFalse(missed["scoped_false_pass"])
        self.assertTrue(missed["known_error_returned_no_mismatch"])
        unsafe = score_search("equivalent","no_mismatch_found_in_scope",valid_witnesses=0,
                              oracle_scope_mismatch=False,oracle_required_unknown=True,complete=True)
        self.assertTrue(unsafe["scoped_false_pass"])

    def test_field_and_unknown_scorer_and_double_exclusion(self):
        row,targets = self.fixture_observation()
        scored = score_extractions([row],targets)
        self.assertEqual(scored["field_structural_exact"],ratio(len(FIELD_PATHS),len(FIELD_PATHS)))
        self.assertEqual(scored["unknown_field_retention"],ratio(1,1))
        row["model_result"] = False
        self.assertEqual(score_extractions([row],targets)["field_structural_exact"],ratio(0,0))

    def test_wrong_citation_and_boolean_zero_not_conflated(self):
        row,targets = self.fixture_observation()
        for field in row["draft"]["fields"]:
            if field["path"] == "reward_never_exceeds_order": field["value"] = 0
            if field["path"] == "rate_bps": field["evidence"][0]["source_id"] = "wrong_source"
        scored = score_extractions([row],targets)
        self.assertEqual(scored["field_structural_exact"]["numerator"],len(FIELD_PATHS)-1)
        self.assertEqual(scored["citation_locator_validity"]["numerator"],scored["citation_locator_validity"]["denominator"]-1)

    def test_failed_documents_and_missing_fields_stay_in_denominator(self):
        row,targets = self.fixture_observation()
        row.pop("draft")
        scored = score_extractions([row],targets)
        self.assertEqual(scored["field_structural_exact"],ratio(0,len(FIELD_PATHS)))
        self.assertEqual(scored["unknown_field_retention"],ratio(0,1))
        self.assertEqual(scored["counts"]["failed_documents"],1)

    def test_duplicate_extractions_do_not_inflate_denominator(self):
        row,targets = self.fixture_observation()
        scored = score_extractions([row,row],targets)
        self.assertEqual(scored["counts"]["attempted_documents"],1)
        self.assertEqual(scored["failures"][-1]["issue"],"unknown_or_duplicate_document")

    def test_baseline_packets_are_identical_answer_free_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            tasks = prepare_baselines(ROOT/"data/generated/v1",directory,count=2)
        forbidden = {"expected","mutation_family","kind","witnesses","reference_result","candidate_result"}
        def check(value):
            if isinstance(value,dict):
                self.assertFalse(forbidden.intersection(value))
                for item in value.values(): check(item)
            if isinstance(value,list):
                for item in value: check(item)
        for task in tasks:
            check(task["input"])
            self.assertEqual(json.loads(baseline_messages(task)[1]["content"]),task["input"])

    def test_baseline_metadata_pairing_and_duplicate_rejection(self):
        with tempfile.TemporaryDirectory() as directory:
            task = prepare_baselines(ROOT/"data/generated/v1",directory,count=1)[0]
        base = {"task_id":task["task_id"],"input_hash":task["input_hash"],"method":"product_engine","verdict":"inconclusive","probe_id":None}
        observations = [base,base,base|{"method":"human_checklist"},base|{"method":"llm_free_reading","model_result":False},base|{"input_hash":"wrong"},base|{"method":"unknown"}]
        result = score_baseline([task],observations)
        self.assertEqual(result["methods"]["product_engine"]["counts"]["observations"],1)
        self.assertEqual(len(result["rejected_observations"]),5)
        self.assertEqual(result["paired_results"]["human_checklist"]["matched_tasks"],0)
        self.assertIsNone(result["methods"]["human_checklist"]["correct_verdicts"]["rate"])

    def test_review_packet_does_not_create_review_or_gold(self):
        with tempfile.TemporaryDirectory() as directory:
            result = prepare_review_packet(directory)
            blank = read_json(Path(directory)/"r1-25-blank-cases.json")
            self.assertIsNone(blank["reviewer"])
            self.assertEqual(blank["review_status"],"pending")
            self.assertEqual(len(blank["cases"]),25)
            self.assertTrue(all(c["expected"]["decision"] is None for c in blank["cases"]))
            self.assertEqual(result["created_gold_labels"],0)
            self.assertEqual(read_json(Path(directory)/"fresh-holdout-template.json")["status"],"not_supplied_not_sealed")

    def test_reuse_evidence_identity_tracks_actual_input_files(self):
        identity = evidence_identity(ROOT/"data/generated/v1","test")
        self.assertEqual(len(identity["dataset_manifest_sha256"]),64)
        self.assertIn("inputs/test/candidate_configs.jsonl",identity["input_label_sha256"])
        self.assertIn("labels/test/expected.jsonl",identity["input_label_sha256"])

    def test_blank_workflow_sessions_are_not_real_timing_measurements(self):
        result = score_sessions([{"origin":"human_session_form_not_observation","reviewer":None}])
        self.assertEqual(result["accepted_sessions"],0)
        self.assertIsNone(result["methods"]["product_workflow"]["median_elapsed_seconds"])
        self.assertEqual(len(result["rejected"]),1)

    def test_model_runner_cannot_relabel_a_double_as_real(self):
        with patch("evaluation.model_tasks.configured_backend",return_value=ScriptedBackend()):
            with self.assertRaisesRegex(ExtractionError,"real_provider_required"):
                asyncio.run(run_free_reading([],"unused_not_written"))


if __name__ == "__main__": unittest.main()
