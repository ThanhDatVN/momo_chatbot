import json
import unittest
from pathlib import Path

from app.schemas import PromotionSpec
from app.verification import SyntheticScope, verify, replay_report
from tests.test_schemas import demo


class ProbeRegressionTests(unittest.TestCase):
    def test_unknown_rounding_does_not_mask_other_differences(self):
        reference = demo("percentage")["reference"] | {"rate_bps": 1500, "cap_vnd": 100000,
                                                        "min_amount_vnd": 200000, "rounding": None, "max_uses": 2}
        changes = [{"max_uses": 3}, {"required_flags": [{"key": "notice", "description": "Received notice", "scope": "Campaign"}]},
                   {"end_at_exclusive": "2026-12-01T00:00:01+07:00"}, {"cap_vnd": 200000}]
        parsed = PromotionSpec.model_validate(reference)
        for change in changes:
            with self.subTest(change=change):
                report = verify(reference, reference | change, scope=SyntheticScope(reference_hash=parsed.content_hash()))
                self.assertEqual(report.status, "mismatch_found")
                self.assertGreater(report.coverage.excluded_required, 0)
                self.assertTrue(replay_report(report).matched)

    def test_zero_minimum_rate_difference_has_nonzero_exact_amount(self):
        reference = demo("percentage")["reference"] | {"rate_bps": 1500, "cap_vnd": 100000,
                                                        "min_amount_vnd": 0, "rounding": None}
        report = verify(reference, reference | {"rate_bps": 150},
                        scope=SyntheticScope(reference_hash=PromotionSpec.model_validate(reference).content_hash()))
        self.assertEqual(report.status, "mismatch_found")
        witnesses = set(report.witness_ids)
        cases = {c.probe_id: c for c in report.cases}
        self.assertTrue(any(p.transaction.amount_vnd == 200 and cases[p.id].reference.reward_vnd == 30 and
                            cases[p.id].candidate.reward_vnd == 3 for p in report.plan.probes if p.id in witnesses))

    def test_published_v01_reports_remain_replayable(self):
        root = Path(__file__).resolve().parents[1]
        for path in (root/"evaluation/results/m4").glob("*.json"):
            bundle = json.loads(path.read_text(encoding="utf-8"))
            if "run" in bundle:
                with self.subTest(path=path.name):
                    self.assertEqual(bundle["run"]["report"]["probe_version"], "promotion-probes-0.1.0")
                    self.assertTrue(replay_report(bundle["run"]["report"]).matched)


if __name__ == "__main__":
    unittest.main()
