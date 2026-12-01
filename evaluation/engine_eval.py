"""Measured engine/search regression. Oracle/labels are consulted AFTER product execution."""
from __future__ import annotations

from collections import Counter, defaultdict
import time
from pathlib import Path

from app.adapters.dataset import DATASET_VERSION, spec_from_corpus, transaction_from_corpus, SYNTHETIC_FLAG
from app.engine import ENGINE_VERSION, evaluate
from app.verification import SyntheticScope, verify
from app.verification.models import PROBE_VERSION, transaction_data, content_hash
from data_tools.validate_dataset import decimal_oracle
from evaluation import EVALUATOR_VERSION
from evaluation.common import ROOT, digest, latency, ratio, rows, write_json, write_rows

KNOWN = {"eligible", "ineligible"}


def evidence_identity(dataset, split):
    paths = [p for folder in ("app/engine","app/verification","app/adapters") for p in (ROOT/folder).rglob("*.py")]
    paths += [ROOT/"app/schemas.py",Path(__file__),ROOT/"evaluation/common.py"]
    return {"evaluator_version":EVALUATOR_VERSION,"engine_version":ENGINE_VERSION,"probe_version":PROBE_VERSION,
            "dataset_manifest_sha256":digest(dataset/"manifest.json"),
            "input_label_sha256":{p.relative_to(dataset).as_posix():digest(p) for folder in ("inputs","labels") for p in sorted((dataset/folder/split).glob("*.jsonl"))},
            "implementation_sha256":content_hash({p.relative_to(ROOT).as_posix():digest(p) for p in paths})}


def outcome(result):
    return {"decision": result.decision, "reward_vnd": result.reward_vnd}


def legacy_transaction(tx):
    return {"currency": tx.currency, "amount_vnd": tx.amount_vnd, "funding_source": tx.funding_source,
            "channel": tx.channel, "new_customer": None if tx.flags is None else tx.flags.get(SYNTHETIC_FLAG),
            "uses_before": tx.uses_before, "at": tx.at.isoformat() if tx.at else None}


def determinate_difference(left, right):
    return left["decision"] in KNOWN and right["decision"] in KNOWN and left != right


def score_search(truth, status, *, valid_witnesses, oracle_scope_mismatch, oracle_required_unknown, complete):
    no_mismatch = status == "no_mismatch_found_in_scope"
    return {"detected": valid_witnesses > 0,
            "scoped_false_pass": no_mismatch and (oracle_scope_mismatch or oracle_required_unknown or not complete),
            "false_alarm_control": truth == "equivalent" and status == "mismatch_found",
            "known_error_returned_no_mismatch": truth == "determinate_error" and no_mismatch}


def replay_record(record):
    witness = record.get("witness")
    if not witness:
        return {"matched": None, "reason": "no_saved_determinate_witness"}
    left = evaluate(record["reference_spec"], witness["transaction"])
    right = evaluate(record["candidate_spec"], witness["transaction"])
    matched = left.model_dump(mode="json") == witness["reference"] and right.model_dump(mode="json") == witness["candidate"]
    return {"matched": matched and determinate_difference(outcome(left), outcome(right)), "engine_version": ENGINE_VERSION}


def evaluate_split(dataset, split, output, *, options=None, limit=None, progress=None):
    options = options or {"max_cases": 200, "time_limit_ms": 2000, "seed": 20261126}
    inputs, labels = dataset/"inputs"/split, dataset/"labels"/split
    ref_rows = {r["policy_id"]: r for r in rows(labels/"references.jsonl") if r["scope"] == "supported"}
    references = {pid: spec_from_corpus(r["reference"], dataset_version=DATASET_VERSION) for pid,r in ref_rows.items()}
    tx_rows = rows(inputs/"transactions.jsonl")
    txs = {r["id"]: r for r in tx_rows}
    expected = {r["transaction_id"]: r["result"] for r in rows(labels/"expected.jsonl")}
    engine_counts = Counter(); engine_times = []; engine_failures = []
    for row in tx_rows:
        begin = time.perf_counter_ns()
        actual = outcome(evaluate(references[row["policy_id"]], transaction_from_corpus(row["input"], dataset_version=DATASET_VERSION)))
        engine_times.append(time.perf_counter_ns()-begin)
        independent = decimal_oracle(ref_rows[row["policy_id"]]["reference"], row["input"])
        engine_counts["cases"] += 1
        engine_counts["correct"] += actual == expected[row["id"]] == independent
        for decision in ("indeterminate", "unsupported"):
            engine_counts[decision+"_expected"] += independent["decision"] == decision
            engine_counts[decision+"_predicted"] += actual["decision"] == decision
            engine_counts[decision+"_correct"] += actual["decision"] == independent["decision"] == decision
        if actual != independent or actual != expected[row["id"]]:
            engine_failures.append({"id": row["id"], "actual": actual, "oracle": independent, "stored_label": expected[row["id"]]})
    # Candidate labels are evaluation-only; they never enter verify/generate_plan.
    candidate_labels = {r["candidate_id"]: r for r in rows(labels/"candidate_labels.jsonl")}
    candidates = rows(inputs/"candidate_configs.jsonl")
    if limit is not None:
        candidates = candidates[:limit]
    counts = Counter(); groups = defaultdict(Counter); times = []; records = []; failures = []
    for index, row in enumerate(candidates, 1):
        pid = row["policy_id"]
        reference = references[pid]
        candidate = spec_from_corpus(row["config"], dataset_version=DATASET_VERSION)
        begin = time.perf_counter_ns()
        report = verify(reference, candidate, scope=SyntheticScope(reference_hash=reference.content_hash()), options=options)
        elapsed = time.perf_counter_ns()-begin
        times.append(elapsed)
        counts["runs"] += 1; counts["status:"+report.status] += 1; counts["stop:"+report.stop_reason] += 1
        label = candidate_labels[row["id"]]
        determinate_label_witnesses = 0
        for witness in label["witnesses"]:
            tx = txs[witness["transaction_id"]]["input"]
            left, right = decimal_oracle(ref_rows[pid]["reference"], tx), decimal_oracle(row["config"], tx)
            if left != witness["reference"] or right != witness["candidate"]:
                failures.append({"id": row["id"], "issue": "stored_witness_oracle_mismatch"})
            determinate_label_witnesses += determinate_difference(left, right)
        truth = "equivalent" if label["kind"] == "equivalent" else "determinate_error" if determinate_label_witnesses else "uncomparable_change" if label["kind"] == "behavior_change" else "unwitnessed_change"
        if truth == "equivalent" and reference.content_hash() != candidate.content_hash():
            failures.append({"id":row["id"],"issue":"equivalent_label_requires_independent_semantic_review"})
            counts["uncertified_equivalent_labels"] += 1
        counts["truth:"+truth] += 1; counts["legacy_kind:"+label["kind"]] += 1
        scope_mismatch = required_unknown = False
        oracle_by_id = {}
        if report.plan:
            for probe in report.plan.probes:
                tx = legacy_transaction(probe.transaction)
                left, right = decimal_oracle(ref_rows[pid]["reference"], tx), decimal_oracle(row["config"], tx)
                oracle_by_id[probe.id] = (left, right)
                scope_mismatch |= determinate_difference(left, right)
                required_unknown |= probe.group == "required" and (left["decision"] not in KNOWN or right["decision"] not in KNOWN)
        valid = invalid = replayed = replay_fail = 0; first = None
        probes = {p.id: p for p in report.plan.probes} if report.plan else {}
        cases = {c.probe_id: c for c in report.cases}
        for case in report.cases:
            left, right = oracle_by_id[case.probe_id]
            counts["generated_engine_results"] += 2
            counts["generated_engine_correct"] += int(case.reference is not None and outcome(case.reference) == left) + int(case.candidate is not None and outcome(case.candidate) == right)
        for witness_id in report.witness_ids:
            case, probe = cases[witness_id], probes[witness_id]
            left, right = oracle_by_id[witness_id]
            verified = determinate_difference(left, right) and outcome(case.reference) == left and outcome(case.candidate) == right
            valid += verified; invalid += not verified
            replay_left, replay_right = evaluate(reference, probe.transaction), evaluate(candidate, probe.transaction)
            replay_ok = replay_left == case.reference and replay_right == case.candidate and verified
            replayed += replay_ok; replay_fail += not replay_ok
            if first is None:
                first = {"probe_id": probe.id, "group": probe.group, "transaction": transaction_data(probe.transaction),
                         "reference": case.reference.model_dump(mode="json"), "candidate": case.candidate.model_dump(mode="json")}
        scored = score_search(truth, report.status, valid_witnesses=valid, oracle_scope_mismatch=scope_mismatch,
                              oracle_required_unknown=required_unknown, complete=report.stop_reason == "completed")
        for key, value in scored.items():
            counts[key] += int(value)
        if truth == "determinate_error": counts["confirmed_detected"] += scored["detected"]
        if label["kind"] == "behavior_change": counts["legacy_detected"] += scored["detected"]
        counts["witnesses"] += valid+invalid; counts["valid_witnesses"] += valid
        counts["uncomparable_cases"] += sum(c.reference is None or c.candidate is None or
            c.reference.decision not in KNOWN or c.candidate.decision not in KNOWN for c in report.cases)
        counts["executed_cases"] += len(report.cases)
        counts["invalid_witnesses"] += invalid; counts["replay_ok"] += replayed; counts["replay_fail"] += replay_fail
        group = groups[label["mutation_family"]]  # AFTER execution, reporting strata only.
        group["runs"] += 1; group["confirmed_errors"] += truth == "determinate_error"
        group["confirmed_detected"] += truth == "determinate_error" and scored["detected"]
        record = {"id": row["id"], "policy_id": pid, "split": split, "dataset_role": "synthetic_regression_already_seen",
                  "truth": truth, "legacy_label_kind": label["kind"], "mutation_family_evaluator_only": label["mutation_family"],
                  "status": report.status, "stop_reason": report.stop_reason, "latency_ns": elapsed,
                  "oracle_scope_mismatch": scope_mismatch, "oracle_required_unknown": required_unknown,
                  "coverage": report.coverage.model_dump(), "valid_witnesses": valid, "invalid_witnesses": invalid,
                  "scoring": scored, "reference_spec": reference.model_dump(mode="json"), "candidate_spec": candidate.model_dump(mode="json"),
                  "options": options, "engine_version": ENGINE_VERSION, "probe_version": PROBE_VERSION,
                  "plan_hash": report.plan_hash, "witness": first}
        records.append(record)
        if invalid or replay_fail or scored["scoped_false_pass"] or (truth == "determinate_error" and not scored["detected"]):
            failures.append({"id": row["id"], "truth": truth, "status": report.status, "stop_reason": report.stop_reason,
                             "invalid_witnesses": invalid, "replay_failures": replay_fail, "scoring": scored})
        if progress and (index % 100 == 0 or index == len(candidates)):
            progress({"split": split, "completed": index, "total": len(candidates), "statuses": dict(Counter(r["status"] for r in records))})
    write_rows(output/f"{split}-candidate-results.jsonl", records)
    write_json(output/f"{split}-failures.json", {"engine_outcome_failures": engine_failures, "search_failures_or_misses": failures})
    summary = {"split": split, "dataset_role": "synthetic_regression_already_seen_not_fresh_holdout", "counts": dict(counts),
               "engine": {"correct_outcomes": ratio(engine_counts["correct"], engine_counts["cases"]),
                          "latency": latency(engine_times),
                          "unknown_recall": ratio(engine_counts["indeterminate_correct"],engine_counts["indeterminate_expected"]),
                          "unknown_precision": ratio(engine_counts["indeterminate_correct"],engine_counts["indeterminate_predicted"]),
                          "unsupported_recall": ratio(engine_counts["unsupported_correct"],engine_counts["unsupported_expected"])},
               "search": {"confirmed_determinate_error_recall": ratio(counts["confirmed_detected"], counts["truth:determinate_error"]),
                          "legacy_behaviour_change_detection": ratio(counts["legacy_detected"], counts["legacy_kind:behavior_change"]),
                          "false_alarm_equivalent_control": ratio(counts["false_alarm_control"], counts["truth:equivalent"]),
                          "scoped_false_pass": ratio(counts["scoped_false_pass"], counts["status:no_mismatch_found_in_scope"]),
                          "known_error_returned_no_mismatch": ratio(counts["known_error_returned_no_mismatch"], counts["truth:determinate_error"]),
                          "witness_validity": ratio(counts["valid_witnesses"], counts["witnesses"]),
                          "witness_replay": ratio(counts["replay_ok"], counts["witnesses"]),
                          "generated_outcome_correctness": ratio(counts["generated_engine_correct"], counts["generated_engine_results"]),
                          "latency": latency(times)}, "by_mutation_evaluator_only": {k:dict(v) for k,v in groups.items()},
               "failure_or_miss_count": len(failures), "options": options,
               "identity":evidence_identity(dataset,split)}
    write_json(output/f"{split}-summary.json", summary)
    return summary
