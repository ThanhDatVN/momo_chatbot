import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pydantic import ValidationError

from app.schemas import MAX_MONEY, PromotionSpec
from app.verification import RunOptions, SyntheticScope, replay_report, verify
from app.verification.models import VerificationReport
from app.verification.probes import generate_plan
from tests.test_schemas import demo

ROOT = Path(__file__).resolve().parents[1]


def run(reference, candidate, **kwargs):
    ref = PromotionSpec.model_validate(reference)
    return verify(ref, candidate, scope=SyntheticScope(reference_hash=ref.content_hash()), **kwargs)


class VerificationTests(unittest.TestCase):
    def test_two_demos_discovered_and_repaired_without_demo_transactions(self):
        for family in ("fixed", "percentage"):
            data = demo(family)
            report = run(data["reference"], data["candidate"])
            self.assertEqual(report.status, "mismatch_found")
            self.assertEqual(report.stop_reason, "completed")
            self.assertTrue(report.witness_ids)
            if family == "fixed":
                self.assertGreater(report.coverage.under_vnd, 0)
                self.assertEqual(report.coverage.over_vnd, 0)
                witnesses = {c.probe_id: c for c in report.cases if c.probe_id in report.witness_ids}
                boundary = [p for p in report.plan.probes if p.id in witnesses and p.transaction.amount_vnd == 20000]
                self.assertTrue(any(witnesses[p.id].reference.reward_vnd == 10000 and
                                    witnesses[p.id].candidate.reward_vnd == 0 for p in boundary))
            else:
                self.assertGreater(report.coverage.over_vnd, 0)
                self.assertEqual(report.coverage.under_vnd, 0)
            self.assertTrue(replay_report(json.loads(report.model_dump_json())).matched)
            corrected = run(data["reference"], copy.deepcopy(data["reference"]))
            self.assertEqual(corrected.status, "no_mismatch_found_in_scope")
            self.assertEqual(corrected.witness_ids, [])
            self.assertEqual((corrected.coverage.over_vnd, corrected.coverage.under_vnd), (0, 0))
            self.assertTrue(replay_report(corrected).matched)

    def test_equivalent_set_order_and_predicate_order(self):
        reference = demo()["reference"] | {"funding_sources": ["wallet", "bank"], "required_flags": [
            {"key": "first_google_play_purchase", "description": "First Google Play purchase", "scope": "Google Play only"},
            {"key": "received_campaign_notification", "description": "Received campaign notice", "scope": "This campaign"},
        ]}
        candidate = copy.deepcopy(reference)
        candidate["funding_sources"].reverse()
        candidate["required_flags"].reverse()
        report = run(reference, candidate)
        self.assertEqual(report.status, "no_mismatch_found_in_scope")
        self.assertEqual(report.reference_hash, report.candidate_hash)
        self.assertEqual(report.coverage.excluded_required, 0)
        self.assertGreater(report.coverage.excluded_diagnostics, 0)
        self.assertTrue(any(any("funding_source+flags" in family for family in p.families)
                            for p in report.plan.probes))

    def test_all_condition_families_expose_differences(self):
        fixed = demo()["reference"]
        percentage = demo("percentage")["reference"]
        changes = [
            (fixed, {"min_amount_vnd": 10000}),
            (fixed, {"min_amount_vnd": 30000}),
            (fixed | {"funding_sources": ["wallet", "bank"]}, {"funding_sources": ["wallet"]}),
            (fixed, {"funding_sources": ["bank"]}),
            (fixed, {"channel": "web"}),
            (fixed, {"start_at": "2026-11-02T00:00:00+07:00"}),
            (fixed, {"end_at_exclusive": "2026-11-20T00:00:00+07:00"}),
            (fixed, {"max_uses": 2}),
            (fixed, {"fixed_amount_vnd": 20000}),
            (fixed, {"required_flags": [{"key": "notice", "description": "Notice received", "scope": "Campaign only"}]}),
            (percentage, {"cap_vnd": 100000}),
            (percentage, {"rate_bps": 900}),
            (percentage, {"rounding": "FLOOR"}),
        ]
        for reference, change in changes:
            with self.subTest(change=change):
                report = run(reference, reference | change)
                self.assertEqual(report.status, "mismatch_found")
                self.assertTrue(replay_report(report).matched)

    def test_plan_contains_both_boundaries_and_eligible_contexts(self):
        reference = PromotionSpec.model_validate(demo("percentage")["reference"])
        candidate = PromotionSpec.model_validate(demo("percentage")["candidate"] | {
            "min_amount_vnd": 80000, "channel": "qr", "funding_sources": ["bank"], "max_uses": 3,
            "start_at": "2026-11-03T00:00:00+07:00", "end_at_exclusive": "2026-11-27T00:00:00+07:00",
        })
        plan = generate_plan(reference, candidate, seed=1)
        self.assertTrue({19999, 20000, 20001, 79999, 80000, 80001, 300000, 1000000}.issubset(plan.amount_values_vnd))
        self.assertTrue({0, 1, 2, 3, 4}.issubset(plan.uses_before_values))
        self.assertTrue({"wallet", "bank"}.issubset(plan.funding_values))
        self.assertIn(candidate.start_at.isoformat(), plan.time_values)
        self.assertIn(reference.end_at_exclusive.isoformat(), plan.time_values)
        for spec in (reference, candidate):
            own = [p.transaction for p in plan.probes if p.group == "required" and p.transaction.channel == spec.channel
                   and p.transaction.funding_source in spec.funding_sources and spec.start_at <= p.transaction.at < spec.end_at_exclusive]
            self.assertTrue(any(tx.amount_vnd >= spec.min_amount_vnd for tx in own))

    def test_unknown_rounding_required_is_inconclusive_and_not_zero(self):
        reference = demo("percentage")["reference"]
        report = run(reference, reference | {"rounding": None})
        self.assertEqual(report.status, "inconclusive")
        self.assertGreater(report.coverage.excluded_required, 0)
        unknown = [c for c in report.cases if "candidate_indeterminate" in c.exclusion_reasons]
        self.assertTrue(any(c.reference.decision == "eligible" for c in unknown))
        self.assertTrue(all(c.delta_vnd is None and c.candidate.reward_vnd is None for c in unknown))
        self.assertEqual((report.coverage.over_vnd, report.coverage.under_vnd), (0, 0))
        self.assertTrue(replay_report(report).matched)

    def test_required_missing_and_unsupported_are_not_diagnostics(self):
        reference = demo()["reference"]
        data = demo()["transaction"]
        for tx, reason in ((data | {"currency": "USD"}, "reference_unsupported"),
                           ({k: v for k, v in data.items() if k != "uses_before"}, "reference_indeterminate")):
            with self.subTest(reason=reason):
                report = run(reference, reference, additional_required=[tx])
                self.assertEqual(report.status, "inconclusive")
                self.assertEqual(report.coverage.excluded_required, 1)
                excluded = [c for c in report.cases if reason in c.exclusion_reasons]
                self.assertTrue(excluded)
                self.assertEqual(report.witness_ids, [])
                self.assertTrue(replay_report(report).matched)

    def test_mismatch_has_priority_over_unknown_and_partial_scope(self):
        data = demo()
        report = run(data["reference"], data["candidate"], additional_required=[{}])
        self.assertEqual(report.status, "mismatch_found")
        self.assertEqual(report.coverage.excluded_required, 1)
        limited = run(data["reference"], data["candidate"], options={"max_cases": 1})
        self.assertEqual(limited.status, "mismatch_found")
        self.assertEqual(limited.stop_reason, "case_limit")
        self.assertGreater(limited.coverage.unexecuted_required, 0)
        self.assertTrue(replay_report(limited).matched)

    def test_zero_reward_eligibility_difference_is_a_witness(self):
        reference = demo()["reference"] | {"fixed_amount_vnd": 0}
        report = run(reference, reference | {"min_comparison": "gt"})
        self.assertEqual(report.status, "mismatch_found")
        self.assertGreater(report.coverage.eligibility_mismatches, 0)
        self.assertEqual(report.coverage.amount_mismatches, 0)
        self.assertEqual((report.coverage.over_vnd, report.coverage.under_vnd), (0, 0))

    def test_over_and_under_do_not_cancel_and_groups_sum_to_total(self):
        reference = demo("percentage")["reference"]
        report = run(reference, reference | {"rate_bps": 500, "cap_vnd": 40000})
        self.assertGreater(report.coverage.over_vnd, 0)
        self.assertGreater(report.coverage.under_vnd, 0)
        required_ids = {p.id for p in report.plan.probes if p.group == "required"}
        deltas = [c.delta_vnd for c in report.cases if c.comparable]
        self.assertEqual(report.coverage.over_vnd, sum(max(d, 0) for d in deltas))
        self.assertEqual(report.coverage.under_vnd, sum(max(-d, 0) for d in deltas))
        required_deltas = [c.delta_vnd for c in report.cases if c.probe_id in required_ids and c.comparable]
        self.assertEqual(report.coverage.required_over_vnd, sum(max(d, 0) for d in required_deltas))
        self.assertEqual(report.coverage.over_vnd, report.coverage.required_over_vnd + report.coverage.diagnostic_over_vnd)
        self.assertEqual(report.coverage.under_vnd, report.coverage.required_under_vnd + report.coverage.diagnostic_under_vnd)

    def test_unapproved_invalid_unsupported_and_stale_are_blocked(self):
        reference = demo()["reference"]
        invalids = [reference | {"min_amount_vnd": False}, reference | {"cap_vnd": 1},
                    reference | {"reward_kind": "bogo"}]
        self.assertEqual(verify(reference, reference).status, "blocked")
        for invalid in invalids:
            report = run(reference, invalid)
            self.assertEqual(report.status, "blocked")
            self.assertIsNone(report.plan)
            self.assertEqual(report.cases, [])
        scope = SyntheticScope(reference_hash="0" * 64)
        stale = verify(reference, reference, scope=scope)
        self.assertEqual(stale.status, "blocked")
        self.assertIn("stale_reference_scope_hash", stale.errors)
        self.assertEqual(run(reference, reference, additional_required=[{"amount_vnd": True}]).status, "blocked")
        self.assertEqual(run(reference, reference, additional_required=[{}] * 33).status, "blocked")

    def test_case_limit_time_limit_cancellation_and_late_witness(self):
        reference = demo()["reference"]
        report = run(reference, reference, options={"max_cases": 1})
        self.assertEqual((report.status, report.stop_reason), ("inconclusive", "case_limit"))
        self.assertEqual(len(report.cases), 1)
        self.assertTrue(replay_report(report).matched)
        with patch("app.verification.runner.time.monotonic_ns", side_effect=[0, 3_000_000_000, 3_000_000_000]):
            timed = run(reference, reference)
        self.assertEqual((timed.status, timed.stop_reason), ("inconclusive", "time_limit"))
        self.assertEqual(timed.cases, [])
        with patch("app.verification.runner.time.monotonic_ns", side_effect=[0, 0, 3_000_000_000, 3_000_000_000]):
            late = run(reference, demo()["candidate"])
        self.assertEqual((late.status, late.stop_reason), ("mismatch_found", "time_limit"))
        cancelled = run(reference, reference, should_stop=lambda: True)
        self.assertEqual((cancelled.status, cancelled.stop_reason), ("inconclusive", "cancelled"))

    def test_execution_errors_are_inconclusive_and_do_not_leak_messages(self):
        reference = demo()["reference"]
        with patch("app.verification.runner.evaluate", side_effect=RuntimeError("secret value")):
            report = run(reference, reference)
        self.assertEqual((report.status, report.stop_reason), ("inconclusive", "engine_error"))
        self.assertNotIn("secret value", report.model_dump_json())
        self.assertEqual(report.coverage.excluded_required, 1)
        with patch("app.verification.runner.generate_plan", side_effect=RuntimeError("secret plan")):
            report = run(reference, reference)
        self.assertEqual(report.status, "inconclusive")
        self.assertNotIn("secret plan", report.model_dump_json())
        clean = run(reference, reference)
        with patch("app.verification.replay.evaluate", side_effect=RuntimeError("secret replay")):
            replay = replay_report(clean)
        self.assertFalse(replay.matched)
        self.assertNotIn("secret replay", replay.model_dump_json())

    def test_seed_determinism_purity_and_no_file_or_label_access(self):
        data = demo("percentage")
        before = copy.deepcopy(data)
        with patch("pathlib.Path.read_text", side_effect=AssertionError("No input/label files allowed")):
            first = run(data["reference"], data["candidate"], options={"seed": 17})
            second = run(data["reference"], data["candidate"], options={"seed": 17})
            third = run(data["reference"], data["candidate"], options={"seed": 18})
        self.assertEqual(data, before)
        self.assertEqual(first.plan_hash, second.plan_hash)
        self.assertEqual(first.cases, second.cases)
        self.assertNotEqual(first.plan_hash, third.plan_hash)
        for change in ({"max_cases": 201}, {"max_cases": True}, {"time_limit_ms": 0}, {"seed": -1}):
            with self.assertRaises(ValidationError):
                RunOptions.model_validate(change)
        with self.assertRaises(ValidationError):
            run(data["reference"], data["candidate"], options=[])

    def test_missing_null_survive_json_and_replay_detects_tampering(self):
        data = demo()
        report = run(data["reference"], data["candidate"])
        wire = json.loads(report.model_dump_json())
        parsed = VerificationReport.model_validate(wire)
        self.assertEqual(report.plan_hash, parsed.plan.digest())
        missing = [p for p in wire["plan"]["probes"] if "missing:currency" in p["families"]]
        self.assertTrue(missing)
        self.assertNotIn("currency", missing[0]["transaction"])
        variants = []
        changed = copy.deepcopy(wire)
        changed["coverage"]["under_vnd"] += 1
        variants.append(changed)
        changed = copy.deepcopy(wire)
        changed["cases"][0]["reference"]["condition_trace"][0]["reason_code"] = "fabricated"
        variants.append(changed)
        changed = copy.deepcopy(wire)
        changed["reference_hash"] = "0" * 64
        variants.append(changed)
        changed = copy.deepcopy(wire)
        changed["engine_version"] = "other"
        variants.append(changed)
        changed = copy.deepcopy(wire)
        changed["plan"]["probes"][0]["group"] = "diagnostic"
        variants.append(changed)
        changed = copy.deepcopy(wire)
        changed["witness_ids"] = []
        variants.append(changed)
        for changed in variants:
            self.assertFalse(replay_report(changed).matched)

    def test_extreme_schema_bounds_and_one_microsecond_window(self):
        reference = demo("percentage")["reference"] | {
            "min_amount_vnd": MAX_MONEY, "min_comparison": "gt", "cap_vnd": MAX_MONEY, "rate_bps": 1,
            "max_uses": 1000000, "start_at": "2026-11-01T00:00:00Z", "end_at_exclusive": "2026-11-01T00:00:00.000001Z",
        }
        report = run(reference, reference)
        self.assertEqual(report.status, "no_mismatch_found_in_scope")
        self.assertTrue(all(0 <= p.transaction.amount_vnd <= MAX_MONEY
                            for p in report.plan.probes if p.transaction.amount_vnd is not None))
        self.assertTrue(replay_report(report).matched)

    def test_cli_report_replay_corrected_and_unapproved_exit_codes(self):
        def cli(*args):
            process = subprocess.run([sys.executable, "-m", "app.verification", *map(str, args)], cwd=ROOT,
                                     capture_output=True, text=True, encoding="utf-8")
            return process.returncode, json.loads(process.stdout)

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "report.json"
            code, summary = cli("--demo", "fixed", "--output", path)
            self.assertEqual((code, summary["status"]), (1, "mismatch_found"))
            code, result = cli("--replay", path)
            self.assertEqual(code, 0)
            self.assertTrue(result["matched"])
            code, result = cli("--demo", "fixed", "--corrected")
            self.assertEqual((code, result["status"]), (0, "no_mismatch_found_in_scope"))
            ref_path = Path(folder) / "reference.json"
            ref_path.write_text(json.dumps(demo()["reference"]), encoding="utf-8")
            code, result = cli("--reference", ref_path, "--candidate", ref_path)
            self.assertEqual((code, result["status"]), (3, "blocked"))


if __name__ == "__main__":
    unittest.main()
