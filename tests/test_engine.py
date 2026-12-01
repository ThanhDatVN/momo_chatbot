import copy
import json
import random
import unittest
from pathlib import Path

from pydantic import ValidationError

from app.adapters.dataset import DATASET_VERSION, spec_from_corpus, transaction_from_corpus
from app.engine import ENGINE_VERSION, evaluate
from app.schemas import PromotionSpec, Transaction
from data_tools.validate_dataset import decimal_oracle
from tests.test_schemas import demo

ROOT = Path(__file__).resolve().parents[1]


def sample_spec():
    return demo("percentage")["reference"] | {
        "min_amount_vnd": 100000, "cap_vnd": 50000,
        "required_flags": [{"key": "synthetic_customer_is_new", "description": "Synthetic new customer",
                            "scope": "Synthetic fixture; not a real service history"}],
    }


def transaction(**changes):
    return (demo("percentage")["transaction"] | {
        "amount_vnd": 100000, "flags": {"synthetic_customer_is_new": True},
    }) | changes


def outcome(result):
    return {"decision": result.decision, "reward_vnd": result.reward_vnd}


class EngineTests(unittest.TestCase):
    def test_original_16_fixture_cases(self):
        fixture = json.loads((ROOT / "data/sandbox-fixture.json").read_text(encoding="utf-8"))
        spec = sample_spec()
        for row in fixture["cases"]:
            raw = row["input"]
            inside = raw["within_approved_window"]
            # Fixture truth is mapped explicitly; this fixture itself does not test timestamp parsing.
            at = None if inside is None else spec["start_at"] if inside else spec["end_at_exclusive"]
            tx = transaction(amount_vnd=raw["amount_vnd"],
                             funding_source="wallet" if raw["funding_source"] == "momo_wallet" else raw["funding_source"],
                             flags={"synthetic_customer_is_new": raw["new_customer"]},
                             uses_before=raw["uses_before"], at=at)
            with self.subTest(case=row["id"]):
                self.assertEqual(outcome(evaluate(spec, tx)), row["expected"])

    def test_new_explicit_engineering_cases(self):
        cases = json.loads((ROOT / "tests/fixtures/engine-cases.json").read_text(encoding="utf-8"))
        self.assertEqual(cases["review_status"], "engineering_authored_pending_human_review")
        for row in cases["cases"]:
            spec = sample_spec() | row.get("spec_changes", {})
            tx = transaction() | row.get("transaction_changes", {})
            for field in row.get("omit_transaction_fields", []):
                del tx[field]
            with self.subTest(case=row["id"]):
                self.assertEqual(outcome(evaluate(spec, tx)), row["expected"])

    def test_demo_outcomes_and_fix(self):
        for family, left, right in (("fixed", 10000, 0), ("percentage", 30000, 40000)):
            data = demo(family)
            self.assertEqual(evaluate(data["reference"], data["transaction"]).reward_vnd, left)
            self.assertEqual(evaluate(data["candidate"], data["transaction"]).reward_vnd, right)
            # The corrected candidate is a separate value; only the exhibited transaction is checked here.
            corrected = copy.deepcopy(data["candidate"])
            key = "min_comparison" if family == "fixed" else "cap_vnd"
            corrected[key] = data["reference"][key]
            self.assertEqual(outcome(evaluate(corrected, data["transaction"])),
                             outcome(evaluate(data["reference"], data["transaction"])))

    def test_trace_keeps_false_unknown_missing_and_null(self):
        tx = transaction(amount_vnd=0, flags={"synthetic_customer_is_new": False})
        del tx["funding_source"]
        tx["uses_before"] = None
        result = evaluate(sample_spec(), tx)
        trace = {t.field_path: t for t in result.condition_trace}
        self.assertEqual(result.decision, "ineligible")
        self.assertEqual(trace["funding_sources"].observed_state, "missing")
        self.assertEqual(trace["max_uses"].observed_state, "null")
        self.assertIs(trace["required_flags.synthetic_customer_is_new"].observed, False)
        self.assertEqual(trace["min_amount_vnd"].observed, 0)
        self.assertEqual(trace["min_amount_vnd"].result, "false")
        self.assertEqual(result.unresolved, ["transaction.funding_source", "transaction.uses_before"])
        self.assertEqual(result.engine_version, ENGINE_VERSION)

    def test_integer_arithmetic_trace(self):
        result = evaluate(sample_spec(), transaction(amount_vnd=100005))
        trace = {t.field_path: t for t in result.condition_trace}
        self.assertEqual(trace["rate_bps"].observed["numerator"], 100005000)
        self.assertEqual(trace["rounding"].observed, 10001)
        self.assertEqual(trace["cap_vnd"].reason_code, "cap_after_rounding")
        self.assertEqual(trace["reward_never_exceeds_order"].observed["after_vnd"], 10001)

    def test_malformed_transaction_rejected_before_any_decision(self):
        changes = [
            {"amount_vnd": True}, {"amount_vnd": 1.0}, {"amount_vnd": "100000"},
            {"amount_vnd": float("nan")}, {"amount_vnd": -1}, {"amount_vnd": float("inf")},
            {"uses_before": False}, {"uses_before": -1}, {"flags": {"unused": 1}},
            {"at": "2026-11-15T12:00:00"}, {"at": 1234}, {"at": "2026-02-30T00:00:00Z"},
            {"currency": 1}, {"channel": False}, {"unknown": "ignored?"},
        ]
        for change in changes:
            with self.subTest(change=change), self.assertRaises(ValidationError):
                evaluate(sample_spec(), transaction(amount_vnd=0) | change)

    def test_pure_repeatable_and_typed_input_revalidated(self):
        spec, tx = sample_spec(), transaction()
        before = copy.deepcopy((spec, tx))
        first = evaluate(spec, tx)
        self.assertEqual(first, evaluate(spec, tx))
        self.assertEqual((spec, tx), before)
        typed_spec = PromotionSpec.model_validate(spec)
        typed_tx = Transaction.model_validate(tx)
        self.assertEqual(first, evaluate(typed_spec, typed_tx))
        broken = typed_spec.model_copy(update={"min_amount_vnd": False})
        with self.assertRaises(ValidationError):
            evaluate(broken, tx)
        with self.assertRaises(ValidationError):
            evaluate(spec, typed_tx.model_copy(update={"amount_vnd": True}))

    def test_decimal_oracle_randomized_arithmetic_and_conditions(self):
        rng = random.Random(20261126)
        legacy = {k: v for k, v in demo("percentage")["reference"].items()
                  if k not in {"schema_version", "calculation_basis", "reward_application", "required_flags"}}
        legacy["new_customer_only"] = True
        for index in range(2000):
            spec = legacy.copy()
            spec.update(rate_bps=rng.randrange(10001), cap_vnd=rng.randrange(1_000_000_001),
                        min_amount_vnd=rng.randrange(100001), min_comparison=rng.choice(["gt", "gte"]),
                        rounding=rng.choice(["HALF_UP", "FLOOR", None]), new_customer_only=rng.choice([True, False]))
            if index % 3 == 0:
                spec.update(reward_kind="fixed", fixed_amount_vnd=rng.randrange(1_000_000_001),
                            rate_bps=None, cap_vnd=None, rounding=None)
            tx = dict(currency=rng.choice(["VND", "VND", "USD", None]), amount_vnd=rng.randrange(1_000_000_000_001),
                      funding_source=rng.choice(["wallet", "other", None]), channel=rng.choice(["app", "web", None]),
                      new_customer=rng.choice([True, False, None]), uses_before=rng.choice([0, 0, 1, None]),
                      at=rng.choice(["2026-11-15T00:00:00+07:00", "2026-12-01T00:00:00+07:00", None]))
            # Half of these focus on supported arithmetic instead of random rejections.
            if index % 2 == 0:
                tx.update(currency="VND", funding_source="wallet", channel="app", new_customer=True,
                          uses_before=0, at="2026-11-15T00:00:00+07:00")
            actual = evaluate(spec_from_corpus(spec, dataset_version=DATASET_VERSION),
                              transaction_from_corpus(tx, dataset_version=DATASET_VERSION))
            with self.subTest(index=index):
                self.assertEqual(outcome(actual), decimal_oracle(spec, tx))

    def test_all_corpus_labels_and_candidate_witnesses(self):
        def rows(path):
            return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]

        counts = {"transactions": 0, "candidates": 0, "witnesses": 0}
        for split in ("train", "validation", "test"):
            folder = ROOT / "data/generated/v1"
            inputs, labels = folder / "inputs" / split, folder / "labels" / split
            refs = {r["policy_id"]: spec_from_corpus(r["reference"], dataset_version=DATASET_VERSION)
                    for r in rows(labels / "references.jsonl") if r["scope"] == "supported"}
            tx_rows = rows(inputs / "transactions.jsonl")
            txs = {r["id"]: transaction_from_corpus(r["input"], dataset_version=DATASET_VERSION) for r in tx_rows}
            observed = {}
            for row in rows(labels / "expected.jsonl"):
                actual = outcome(evaluate(refs[row["policy_id"]], txs[row["transaction_id"]]))
                self.assertEqual(actual, row["result"], row["transaction_id"])
                observed[row["transaction_id"]] = actual
                counts["transactions"] += 1
            configs = {r["id"]: r for r in rows(inputs / "candidate_configs.jsonl")}
            for label in rows(labels / "candidate_labels.jsonl"):
                candidate = spec_from_corpus(configs[label["candidate_id"]]["config"], dataset_version=DATASET_VERSION)
                witnesses = []
                for row in tx_rows:
                    if row["policy_id"] != label["policy_id"]:
                        continue
                    left = observed[row["id"]]
                    right = outcome(evaluate(candidate, txs[row["id"]]))
                    if left != right:
                        witnesses.append({"transaction_id": row["id"], "reference": left, "candidate": right})
                self.assertEqual(witnesses, label["witnesses"], label["candidate_id"])
                counts["candidates"] += 1
                counts["witnesses"] += len(witnesses)
        self.assertEqual(counts, {"transactions": 2670, "candidates": 1050, "witnesses": 3560})


if __name__ == "__main__":
    unittest.main()
