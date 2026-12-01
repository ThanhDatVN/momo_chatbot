import copy
import json
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.adapters.dataset import spec_from_corpus
from app.adapters.public_seed import draft_from_public_seed
from app.main import app
from app.schemas import PromotionSpec, Transaction

ROOT = Path(__file__).resolve().parents[1]


def demo(name="fixed"):
    return json.loads((ROOT / f"examples/{name}.json").read_text(encoding="utf-8"))


class SchemaTests(unittest.TestCase):
    def test_two_families_round_trip(self):
        for family in ("fixed", "percentage"):
            for role in ("reference", "candidate"):
                spec = PromotionSpec.model_validate(demo(family)[role])
                self.assertEqual(spec, PromotionSpec.model_validate_json(spec.model_dump_json()))

    def test_missing_null_zero_false_and_unconstrained(self):
        tx = Transaction.model_validate({"amount_vnd": 0, "uses_before": 0, "flags": {"known": False}})
        self.assertEqual(tx.amount_vnd, 0)
        self.assertIs(tx.flags["known"], False)
        self.assertNotIn("currency", tx.model_fields_set)
        self.assertIn("currency", Transaction(currency=None).model_fields_set)
        self.assertEqual(PromotionSpec.model_validate(demo()["reference"]).required_flags, [])
        for value in (None, False, "0", 0.0):
            raw = demo()["reference"]
            raw["min_amount_vnd"] = value
            with self.subTest(value=value), self.assertRaises(ValidationError):
                PromotionSpec.model_validate(raw)
        raw = demo()["reference"]
        del raw["min_amount_vnd"]
        with self.assertRaises(ValidationError):
            PromotionSpec.model_validate(raw)

    def test_malformed_specs_rejected(self):
        changes = [
            {"fixed_amount_vnd": -1}, {"rate_bps": 0}, {"rounding": "FLOOR"},
            {"reward_never_exceeds_order": 1}, {"reward_never_exceeds_order": False},
            {"funding_sources": []}, {"funding_sources": ["wallet"] * 17},
            {"max_uses": 0}, {"max_uses": True}, {"min_comparison": "ge"},
            {"start_at": "2026-11-01T00:00:00"}, {"start_at": 1},
            {"start_at": "2026-11-01T00:00:00+07:99"},
            {"end_at_exclusive": "2026-10-01T00:00:00+07:00"},
            {"schema_version": "promotion-data-0.1"}, {"unrecognized": 0},
            {"fixed_amount_vnd": 1_000_000_000_001},
        ]
        for change in changes:
            with self.subTest(change=change), self.assertRaises(ValidationError):
                PromotionSpec.model_validate(demo()["reference"] | change)

    def test_partial_percentage_requires_explicit_rounding_key(self):
        raw = demo("percentage")["reference"]
        raw["rounding"] = None
        self.assertIsNone(PromotionSpec.model_validate(raw).rounding)
        del raw["rounding"]
        with self.assertRaises(ValidationError):
            PromotionSpec.model_validate(raw)

    def test_checked_in_json_schema_matches_parser(self):
        exported = json.loads((ROOT / "schemas/promotion-app-0.1.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(exported, PromotionSpec.model_json_schema())

    def test_semantic_hash_normalizes_sets_flags_and_timezone(self):
        raw = demo()["reference"]
        raw["funding_sources"] = ["wallet", "bank", "wallet"]
        first = PromotionSpec.model_validate(raw)
        other = copy.deepcopy(raw)
        other["funding_sources"] = ["bank", "wallet"]
        other["start_at"] = "2026-10-31T17:00:00Z"
        self.assertEqual(first.content_hash(), PromotionSpec.model_validate(other).content_hash())
        other["min_comparison"] = "gt"
        self.assertNotEqual(first.content_hash(), PromotionSpec.model_validate(other).content_hash())

    def test_public_seeds_remain_pending_and_partial(self):
        seeds = json.loads((ROOT / "data/policy-seeds.json").read_text(encoding="utf-8"))
        for seed in seeds["policies"]:
            draft = draft_from_public_seed(seed)
            self.assertTrue(draft.unresolved)
            self.assertTrue(all(f.reviewer_decision == "pending" for f in draft.fields))
            with self.assertRaises(ValidationError):
                PromotionSpec.model_validate({f.path: f.value for f in draft.fields})
            with self.assertRaises(ValueError):
                spec_from_corpus(seed, dataset_version="promotion-data-0.1")
        guardian = draft_from_public_seed(next(s for s in seeds["policies"] if s["id"] == "guardian_seed"))
        threshold = next(f for f in guardian.fields if f.path == "min_amount_vnd")
        self.assertIsNone(threshold.value)
        self.assertEqual(threshold.semantic_status, "not_stated")

    def test_corpus_adapter_and_no_false_to_old_customer_rule(self):
        path = ROOT / "data/generated/v1/labels/train/references.jsonl"
        raw = next(r["reference"] for line in path.read_text(encoding="utf-8").splitlines()
                   if (r := json.loads(line))["scope"] == "supported")
        spec = spec_from_corpus(raw, dataset_version="promotion-data-0.1")
        self.assertEqual(spec.required_flags[0].key, "synthetic_customer_is_new")
        self.assertEqual(spec_from_corpus(raw | {"new_customer_only": False},
                                         dataset_version="promotion-data-0.1").required_flags, [])
        with self.assertRaises(ValueError):
            spec_from_corpus(raw, dataset_version="research-seeds-0.2")

    def test_health_and_private_files(self):
        with TestClient(app) as client:
            self.assertEqual(client.get("/health").json()["schema_version"], "promotion-app-0.1")
            for path in ("/data/policy-seeds.json", "/data/generated/v1/labels/train/references.jsonl", "/.env"):
                self.assertEqual(client.get(path).status_code, 404)


if __name__ == "__main__":
    unittest.main()
