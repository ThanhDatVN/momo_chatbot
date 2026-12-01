"""Contract checks with fixed, independently specified monetary expectations."""
import copy
import hashlib
import json
import unittest
from pathlib import Path

from build_dataset import build_rows, decide, dumps, make_transactions
from validate_dataset import decimal_oracle, validate

ROOT = Path(__file__).resolve().parents[1]


def sample_spec():
    return {"currency": "VND", "reward_kind": "percentage_capped",
            "fixed_amount_vnd": None, "rate_bps": 1000, "cap_vnd": 50000,
            "min_amount_vnd": 100000, "min_comparison": "gte", "rounding": "HALF_UP",
            "funding_sources": ["wallet"], "channel": "app", "new_customer_only": True,
            "max_uses": 1, "start_at": "2026-01-01T00:00:00+07:00",
            "end_at_exclusive": "2026-02-01T00:00:00+07:00",
            "reward_never_exceeds_order": True}


def transaction(**changes):
    result = {"currency": "VND", "amount_vnd": 100000, "funding_source": "wallet",
              "channel": "app", "new_customer": True, "uses_before": 0,
              "at": "2026-01-02T00:00:00+07:00"}
    result.update(changes)
    return result


class DatasetTests(unittest.TestCase):
    def check_both(self, spec, tx, expected):
        self.assertEqual(decide(spec, tx), expected)
        self.assertEqual(decimal_oracle(spec, tx), expected)

    def test_independent_fixture_16_cases(self):
        fixture = json.loads((ROOT/"data/sandbox-fixture.json").read_text(encoding="utf-8"))
        spec = sample_spec()
        for row in fixture["cases"]:
            x = row["input"]
            at = spec["start_at"] if x["within_approved_window"] else spec["end_at_exclusive"]
            if x["within_approved_window"] is None:
                at = None
            funding = "wallet" if x["funding_source"] == "momo_wallet" else x["funding_source"]
            tx = transaction(amount_vnd=x["amount_vnd"], funding_source=funding,
                             new_customer=x["new_customer"], uses_before=x["uses_before"], at=at)
            with self.subTest(row=row["id"]):
                self.check_both(spec, tx, row["expected"])

    def test_rounding_and_missing_rule(self):
        spec = sample_spec()
        tx = transaction(amount_vnd=100005)
        self.check_both(spec, tx, {"decision": "eligible", "reward_vnd": 10001})
        spec["rounding"] = "FLOOR"
        self.check_both(spec, tx, {"decision": "eligible", "reward_vnd": 10000})
        spec["rounding"] = None
        self.check_both(spec, tx, {"decision": "indeterminate", "reward_vnd": None})

    def test_timezone_and_half_open_window(self):
        spec = sample_spec()
        self.check_both(spec, transaction(at="2025-12-31T17:00:00+00:00"),
                        {"decision": "eligible", "reward_vnd": 10000})
        self.check_both(spec, transaction(at=spec["end_at_exclusive"]),
                        {"decision": "ineligible", "reward_vnd": 0})

    def test_fixed_discount_clamped_to_order(self):
        spec = sample_spec()
        spec.update(reward_kind="fixed", fixed_amount_vnd=20000, min_amount_vnd=0)
        self.check_both(spec, transaction(amount_vnd=5000),
                        {"decision": "eligible", "reward_vnd": 5000})

    def test_changed_rate_can_be_masked_by_cap(self):
        spec = sample_spec()
        spec.update(min_amount_vnd=399000, rate_bps=3000, cap_vnd=10000)
        candidate = copy.deepcopy(spec)
        candidate["rate_bps"] = 300
        probes = make_transactions(spec, "test")
        self.assertTrue(all(decide(spec, r["input"]) == decide(candidate, r["input"]) for r, _ in probes))

    def test_reproducibility_without_filesystem_mutation(self):
        first, counts = build_rows()
        second, second_counts = build_rows()
        self.assertEqual(counts, second_counts)
        for filename in first:
            one = "".join(dumps(r)+"\n" for r in first[filename]).encode()
            two = "".join(dumps(r)+"\n" for r in second[filename]).encode()
            self.assertEqual(hashlib.sha256(one).hexdigest(), hashlib.sha256(two).hexdigest())

    def test_existing_dataset_independent_validation(self):
        report = validate(ROOT/"data/generated/v1")
        self.assertTrue(report["passed"], report["errors"])


if __name__ == "__main__":
    unittest.main()
