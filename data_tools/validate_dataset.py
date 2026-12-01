"""Validate generated data using an independent Decimal oracle and invariants."""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from datetime import datetime
from decimal import Decimal, ROUND_FLOOR, ROUND_HALF_UP
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def decimal_oracle(spec, tx):
    currency = tx["currency"]
    if currency is not None and currency != "VND":
        return {"decision": "unsupported", "reward_vnd": None}
    unknown = currency is None
    reject = False
    amount = tx["amount_vnd"]
    if amount is None:
        unknown = True
    elif spec["min_comparison"] == "gte":
        reject |= amount < spec["min_amount_vnd"]
    else:
        reject |= amount <= spec["min_amount_vnd"]
    for field, accepted in [("funding_source", spec["funding_sources"]),
                            ("channel", [spec["channel"]])]:
        if tx[field] is None:
            unknown = True
        elif tx[field] not in accepted:
            reject = True
    if spec["new_customer_only"]:
        if tx["new_customer"] is None:
            unknown = True
        elif tx["new_customer"] is False:
            reject = True
    if tx["uses_before"] is None:
        unknown = True
    elif tx["uses_before"] >= spec["max_uses"]:
        reject = True
    if tx["at"] is None:
        unknown = True
    else:
        stamp = datetime.fromisoformat(tx["at"])
        if stamp < datetime.fromisoformat(spec["start_at"]) or stamp >= datetime.fromisoformat(spec["end_at_exclusive"]):
            reject = True
    if reject:
        return {"decision": "ineligible", "reward_vnd": 0}
    if unknown:
        return {"decision": "indeterminate", "reward_vnd": None}
    if spec["reward_kind"] == "fixed":
        reduction = Decimal(spec["fixed_amount_vnd"])
    else:
        reduction = Decimal(amount)*Decimal(spec["rate_bps"])/Decimal(10000)
        if spec["rounding"] is None and reduction != reduction.to_integral_value():
            return {"decision": "indeterminate", "reward_vnd": None}
        rounding = ROUND_HALF_UP if spec["rounding"] == "HALF_UP" else ROUND_FLOOR
        reduction = min(reduction.quantize(Decimal("1"), rounding=rounding), Decimal(spec["cap_vnd"]))
    return {"decision": "eligible", "reward_vnd": int(min(Decimal(amount), reduction))}


def load_lines(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def validate(folder):
    manifest = json.loads((folder/"manifest.json").read_text(encoding="utf-8"))
    errors, checked_results, checked_candidates, checked_witnesses = [], 0, 0, 0
    policy_sets, hashes, document_texts = {}, {}, {}
    forbidden = {"expected", "result", "mutation_family", "probe_family", "witnesses", "reference"}
    for record in manifest["files"]:
        path = folder/record["path"]
        content = path.read_bytes()
        if hashlib.sha256(content).hexdigest() != record["sha256"]:
            errors.append("Hash mismatch: "+record["path"])
        rows = load_lines(path)
        if len(rows) != record["rows"]:
            errors.append("Row count mismatch: "+record["path"])
        if record["path"].startswith("inputs/"):
            for row in rows:
                if forbidden.intersection(row):
                    errors.append("Answer-bearing input fields: "+record["path"])
    for split in manifest["counts"]:
        inputs = folder/"inputs"/split
        labels = folder/"labels"/split
        documents = load_lines(inputs/"documents.jsonl")
        references = load_lines(labels/"references.jsonl")
        refs = {r["policy_id"]: r["reference"] for r in references if r["scope"] == "supported"}
        ref_rows = {r["policy_id"]: r for r in references}
        tx_rows = load_lines(inputs/"transactions.jsonl")
        txs = {r["id"]: r for r in tx_rows}
        config_rows = load_lines(inputs/"candidate_configs.jsonl")
        configs = {r["id"]: r for r in config_rows}
        exps = load_lines(labels/"expected.jsonl")
        candidate_labels = load_lines(labels/"candidate_labels.jsonl")
        if len(txs) != len(tx_rows) or len(configs) != len(config_rows):
            errors.append("Duplicate input IDs: "+split)
        if len(ref_rows) != len(references):
            errors.append("Duplicate policy IDs: "+split)
        expected_keys = [e["transaction_id"] for e in exps]
        if set(expected_keys) != set(txs) or len(expected_keys) != len(set(expected_keys)):
            errors.append("Missing/duplicate transaction labels: "+split)
        candidate_keys = [c["candidate_id"] for c in candidate_labels]
        if set(candidate_keys) != set(configs) or len(candidate_keys) != len(set(candidate_keys)):
            errors.append("Missing/duplicate candidate labels: "+split)
        if len(documents) != len({d["id"] for d in documents}):
            errors.append("Duplicate document IDs: "+split)
        for doc in documents:
            if doc["policy_id"] not in ref_rows or doc["id"] not in ref_rows[doc["policy_id"]]["document_ids"]:
                errors.append("Unresolved document reference: "+doc["id"])
        for row in exps:
            tx = txs[row["transaction_id"]]
            if tx["policy_id"] != row["policy_id"]:
                errors.append("Expected policy mismatch")
            result = decimal_oracle(refs[row["policy_id"]], tx["input"])
            if result != row["result"]:
                errors.append("Oracle mismatch: "+row["transaction_id"])
            checked_results += 1
        for label in candidate_labels:
            candidate = configs[label["candidate_id"]]
            pid = label["policy_id"]
            if candidate["policy_id"] != pid:
                errors.append("Candidate policy mismatch")
            observed = []
            for tx in tx_rows:
                if tx["policy_id"] != pid:
                    continue
                left = decimal_oracle(refs[pid], tx["input"])
                right = decimal_oracle(candidate["config"], tx["input"])
                if left != right:
                    observed.append({"transaction_id": tx["id"], "reference": left, "candidate": right})
            if observed != label["witnesses"]:
                errors.append("Witness mismatch: "+label["candidate_id"])
            if label["kind"] == "equivalent" and observed:
                errors.append("Equivalent control differs")
            if label["kind"] == "behavior_change" and not observed:
                errors.append("No independent witness")
            if label["kind"] == "unwitnessed_change" and observed:
                errors.append("Unexpected witness in an unwitnessed label")
            checked_candidates += 1
            checked_witnesses += len(observed)
        actual_counts = {"supported_policies": len(refs), "scope_controls": len(references)-len(refs),
                         "documents": len(documents), "candidate_configs": len(config_rows),
                         "transactions": len(tx_rows),
                         "behavior_changes": sum(x["kind"] == "behavior_change" for x in candidate_labels),
                         "unwitnessed_changes": sum(x["kind"] == "unwitnessed_change" for x in candidate_labels),
                         "equivalent_controls": sum(x["kind"] == "equivalent" for x in candidate_labels),
                         "decisions": dict(Counter(e["result"]["decision"] for e in exps))}
        for key, value in actual_counts.items():
            if value != manifest["counts"][split][key]:
                errors.append(f"Manifest count mismatch: {split}/{key}")
        policy_sets[split] = set(ref_rows)
        hashes[split] = {hashlib.sha256(json.dumps(s, sort_keys=True).encode()).hexdigest() for s in refs.values()}
        document_texts[split] = {d["text"] for d in documents}
    splits = list(policy_sets)
    for i, left in enumerate(splits):
        for right in splits[i+1:]:
            if policy_sets[left] & policy_sets[right]:
                errors.append(f"Policy leakage: {left}/{right}")
            if hashes[left] & hashes[right]:
                errors.append(f"Canonical spec leakage: {left}/{right}")
            if document_texts[left] & document_texts[right]:
                errors.append(f"Exact supported-document leakage: {left}/{right}")
    return {"passed": not errors, "dataset_version": manifest["dataset_version"],
            "oracle": "Independent Decimal implementation, not an LLM",
            "checked_transaction_labels": checked_results,
            "checked_candidates": checked_candidates, "checked_witnesses": checked_witnesses,
            "split_checks": "No identical programs/canonical supported specs/document text across splits",
            "limits": "Finite synthetic specifications; not human business approval or model accuracy",
            "errors": errors}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", default="data/generated/v1")
    args = parser.parse_args()
    folder = (ROOT/args.dataset).resolve()
    if not folder.is_relative_to(ROOT):
        raise SystemExit("Dataset must stay in the workspace")
    report = validate(folder)
    (folder/"validation-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
