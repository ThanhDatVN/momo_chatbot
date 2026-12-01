import asyncio
from collections import Counter
import json
import os
import platform
from pathlib import Path
import sys

from app.adapters.dataset import DATASET_VERSION, spec_from_corpus
from app.extraction.models import ExtractionError
from app.extraction.providers import configured_backend, probe_availability
from app.storage.sqlite import SQLiteStore
from app.verification.models import PROBE_VERSION, content_hash
from app.engine import ENGINE_VERSION, evaluate
from evaluation import EVALUATOR_VERSION
from evaluation.common import ROOT, digest, latency, read_json, rows, ratio, timestamp, write_json, write_rows
from evaluation.engine_eval import evaluate_split, replay_record, outcome, evidence_identity
from evaluation.extraction_eval import score_extractions
from evaluation.baselines import prepare_baselines, score_baseline
from evaluation.model_tasks import run_extraction, run_free_reading
from evaluation.reviews import audit_reviews, prepare_review_packet
from evaluation.workflow_eval import evaluate_workflow, score_sessions


def reviewed_engine(review_audit):
    results = []; total = correct = 0
    for entry in review_audit["usable_declared_review_files"]:
        value = read_json(ROOT/entry["path"])
        for case in value["cases"]:
            actual = outcome(evaluate(value["spec"],case["transaction"]))
            total += 1; correct += actual == case["expected"]
            results.append({"file":entry["path"],"case_id":case["id"],"correct":actual == case["expected"],"actual":actual})
    return {"status":"measured_on_declared_review_files" if total else "not_measured_no_reviewed_cases",
            "correct":ratio(correct,total), "cases":results, "reviewer_metadata_note":"Supplied human declarations, not evaluator approval or identity verification"}


def run(output, *, dataset=None, splits=("train","validation","test"), run_model=False, model_limit=12,
        baseline_count=12, reuse_engine=False, baseline_responses=None, workflow_sessions=None, progress=None):
    output = Path(output).resolve(); output.mkdir(parents=True, exist_ok=True)
    dataset = (dataset or ROOT/"data/generated/v1").resolve()
    if not splits or len(splits) != len(set(splits)):
        raise ValueError("Each regression split must be selected exactly once")
    manifest = read_json(dataset/"manifest.json")
    for entry in manifest["files"]:
        if digest(dataset/entry["path"]) != entry["sha256"]:
            raise ValueError("Dataset content differs from manifest: "+entry["path"])
    review_audit = audit_reviews()
    packet = prepare_review_packet(ROOT/"evaluation/review-packet")
    options = {"max_cases":200,"time_limit_ms":2000,"seed":20261126}
    engine_out = output/"engine"; engine_out.mkdir(exist_ok=True)
    summaries = []
    for split in splits:
        path = engine_out/f"{split}-summary.json"
        if reuse_engine and path.is_file():
            saved_manifest = read_json(output/"artifact-manifest.json")
            for filename in (f"{split}-summary.json",f"{split}-candidate-results.jsonl",f"{split}-failures.json"):
                artifact = engine_out/filename
                if saved_manifest["files"].get("engine/"+filename) != digest(artifact):
                    raise ValueError("Saved engine evidence hash differs; rerun without --reuse-engine")
            summary = read_json(path)
            records = rows(engine_out/f"{split}-candidate-results.jsonl")
            if summary.get("identity") != evidence_identity(dataset,split) or summary["options"] != options or any(r["engine_version"] != ENGINE_VERSION or r["probe_version"] != PROBE_VERSION or r["options"] != options for r in records):
                raise ValueError("Existing engine evidence has another version/options; rerun without --reuse-engine")
            summaries.append(summary)
        else:
            summaries.append(evaluate_split(dataset,split,engine_out,options=options,progress=progress))
    all_records = [r for split in splits for r in rows(engine_out/f"{split}-candidate-results.jsonl")]
    counts = Counter()
    for summary in summaries: counts.update(summary["counts"])
    replays = [{"id":r["id"], "split":r["split"], **replay_record(r)} for r in all_records if r["witness"]]
    write_rows(output/"saved-witness-replay.jsonl", replays)
    aggregate = {"counts":dict(counts),
        "confirmed_error_detection":ratio(counts["confirmed_detected"],counts["truth:determinate_error"]),
        "false_alarm_controls":ratio(counts["false_alarm_control"],counts["truth:equivalent"]),
        "scoped_false_pass":ratio(counts["scoped_false_pass"],counts["status:no_mismatch_found_in_scope"]),
        "witness_validity":ratio(counts["valid_witnesses"],counts["witnesses"]),
        "witness_replay":ratio(counts["replay_ok"],counts["witnesses"]),
        "saved_first_witness_replay":ratio(sum(r["matched"] for r in replays),len(replays)),
        "generated_outcome_correctness":ratio(counts["generated_engine_correct"],counts["generated_engine_results"]),
        "uncomparable_executed_cases":ratio(counts["uncomparable_cases"],counts["executed_cases"]),
        "verification_latency":latency([r["latency_ns"] for r in all_records]),
        "engine_correct_outcomes":ratio(sum(s["engine"]["correct_outcomes"]["numerator"] for s in summaries),sum(s["engine"]["correct_outcomes"]["denominator"] for s in summaries))}
    discoveries = [r for r in all_records if r["truth"] == "unwitnessed_change" and r["valid_witnesses"]]
    write_rows(output/"new-synthetic-witnesses.jsonl",discoveries)
    aggregate["new_witnesses_for_previously_unwitnessed_candidates"] = len(discoveries)
    aggregate["discovery_note"] = "New synthetic witnesses are separate from the pre-existing 849-error recall denominator; dataset labels are not modified or human-approved"
    write_json(output/"inconclusive-runs.json", [{"id":r["id"],"split":r["split"],"truth":r["truth"],"coverage":r["coverage"],"stop_reason":r["stop_reason"]} for r in all_records if r["status"] == "inconclusive"])
    tasks = prepare_baselines(dataset, ROOT/"evaluation/review-packet/baselines",count=baseline_count)
    train_results = {r["id"]:r for r in all_records if r["split"] == "train"}
    product_observations = []
    for task in tasks:
        record = train_results.get(task["task_id"].removeprefix("baseline_"))
        if record:
            if record["plan_hash"] != task["input"]["domain"]["plan_hash"]:
                raise ValueError("Baseline/product declared input domain does not match")
            product_observations.append({"task_id":task["task_id"],"input_hash":task["input_hash"],"method":"product_engine",
                "verdict":{"mismatch_found":"mismatch","no_mismatch_found_in_scope":"no_mismatch","inconclusive":"inconclusive","blocked":"unsupported"}[record["status"]],
                "probe_id":record["witness"]["probe_id"] if record["witness"] else None,"elapsed_seconds":record["latency_ns"]/1_000_000_000})
    write_rows(output/"product-baseline-observations.jsonl",product_observations)
    availability = asyncio.run(probe_availability())
    model_ready = False; config_error = None
    try:
        configured_backend(); model_ready = True
    except (ExtractionError,ValueError) as exc:
        config_error = exc.code if isinstance(exc,ExtractionError) else "invalid_provider_configuration"
    extractions = []; llm = []
    if run_model and model_ready:
        db_path = os.getenv("PROMOTION_DB",str(ROOT/".runtime/promotion.sqlite3"))
        extractions = asyncio.run(run_extraction(dataset,output,limit=model_limit,db_path=db_path))
        llm = asyncio.run(run_free_reading(tasks,output,db_path=db_path))
    targets = {}
    for split in splits:
        ref_map = {r["policy_id"]:r for r in rows(dataset/"labels"/split/"references.jsonl")}
        for doc in rows(dataset/"inputs"/split/"documents.jsonl"):
            ref = ref_map[doc["policy_id"]]
            targets[doc["id"]] = {"text":doc["text"],"scope":ref["scope"],
                "spec":spec_from_corpus(ref["reference"],dataset_version=DATASET_VERSION).model_dump(mode="json") if ref["reference"] else None}
    extraction = score_extractions(extractions,targets)
    extraction.update(status="measured_synthetic_model_outputs" if extractions else "not_measured_no_model_calls",
        eligible_synthetic_documents=len(targets), provider_configuration_error=config_error)
    human = rows(baseline_responses) if baseline_responses else []
    comparison = score_baseline(tasks,product_observations+human+llm)
    comparison["tasks_prepared"] = len(tasks)
    comparison["human_observations_supplied"] = sum(o.get("method") == "human_checklist" for o in human)
    comparison["llm_observations_executed"] = len(llm)
    workflow = evaluate_workflow(ROOT)
    sessions = score_sessions(rows(workflow_sessions) if workflow_sessions else [])
    workflow["supplied_user_sessions"] = sessions
    before = []
    for split in splits:
        path = output/"before-probe-fix"/f"{split}-summary.json"
        if path.exists(): before.append(read_json(path))
    before_after = {"before_probe_version":"promotion-probes-0.1.0","after_probe_version":PROBE_VERSION,
        "before_detection":ratio(sum(s["counts"].get("confirmed_detected",0) for s in before),sum(s["counts"].get("truth:determinate_error",0) for s in before)),
        "after_detection":aggregate["confirmed_error_detection"],
        "cause":"Fractional baseline rewards with unknown rounding masked otherwise decidable eligibility/rate/cap differences",
        "fix":"Shared integer-reward amount period for both rates; nonzero exact amounts even for minimum zero; unknown fractional probes retained; v0.1 replay retained"}
    calls = [c for row in extractions for c in row.get("calls",row.get("receipt",{}).get("calls",[]))]+[c for o in llm for c in o.get("calls",[])]
    known_usage = [c for c in calls if c["input_tokens"] is not None and c["output_tokens"] is not None]
    metrics = {"real_provider_calls":len(calls),"input_tokens_known_calls":sum(c["input_tokens"] for c in known_usage) if known_usage else None,
        "output_tokens_known_calls":sum(c["output_tokens"] for c in known_usage) if known_usage else None,
        "usage_known_call_coverage":ratio(len(known_usage),len(calls)),
        "charged_or_reserved_microusd_this_run":sum(c["charge_microusd"] for c in calls),
        "model_latency_ms":[c["latency_ms"] for c in calls] if calls else None,
        "human_edit_effort":sessions if sessions["accepted_sessions"] else None,
        "note":"None means not measured, not zero effort/tokens. Prices/reservations use the shared project ledger; no synthetic API usage substituted."}
    reviewed = reviewed_engine(review_audit)
    passed = (not any(counts[k] for k in ("invalid_witnesses","replay_fail","scoped_false_pass","false_alarm_control","uncertified_equivalent_labels"))
              and all(r["matched"] for r in replays)
              and aggregate["engine_correct_outcomes"]["numerator"] == aggregate["engine_correct_outcomes"]["denominator"]
              and counts["generated_engine_correct"] == counts["generated_engine_results"] and workflow["passed"])
    manifest_inputs = {f["path"]:f["sha256"] for f in manifest["files"]}
    source_files = [p for folder in ("evaluation","app") for p in (ROOT/folder).rglob("*.py") if "results" not in p.parts]
    report = {"report_version":EVALUATOR_VERSION,"checked_at":timestamp(),"python":platform.python_version(),"platform":platform.system(),
        "dataset_version":manifest["dataset_version"],"dataset_manifest_sha256":digest(dataset/"manifest.json"),
        "dataset_file_sha256":manifest_inputs,"engine_version":ENGINE_VERSION,"probe_version":PROBE_VERSION,"seed":options["seed"],
        "engine_evidence_reused":reuse_engine,"selected_regression_splits":list(splits),
        "technical_regression_passed":passed,"milestone_status":"IN_PROGRESS_REVIEW_MODEL_BASELINES_PENDING",
        "review_inventory":review_audit,"review_packet":packet,
        "groups":{"synthetic_regression":{"role":"already_seen_train_validation_test_not_sealed_holdout","splits":summaries,"aggregate":aggregate},
                  "reviewed":reviewed,"fresh_holdout":{"status":"not_supplied","cases":0,"metrics":None}},
        "extraction":extraction,"workflow":workflow,"baselines":comparison,"provider_availability":availability,
        "provider_execution":{"requested":run_model,"configured":model_ready,"configuration_error":config_error},
        "model_and_effort_measurements":metrics,"before_after_fix":before_after,
        "limits":["No real reviewer/session identities or gold approvals were created. R1/R2 remain pending if audit has no evidence",
                  "Original train/validation/test have been used for regression, including debugging this fix; no new holdout claim",
                  "Mechanical citation validity is separate from human-labelled semantic support",
                  "Known-error recall, scoped false pass, inconclusive coverage and equivalent-control false alarms have different denominators",
                  "No claim of workflow time saved, model superiority, ROI or MoMo financial losses from synthetic scenarios"],
        "source_sha256":{p.relative_to(ROOT).as_posix():digest(p) for p in sorted(source_files)}}
    write_json(output/"report.json",report)
    write_json(output/"artifact-manifest.json", {"created_at":timestamp(),"files":{
        p.relative_to(output).as_posix():digest(p) for p in sorted(output.rglob("*")) if p.is_file() and p.name != "artifact-manifest.json"},
        "review_packet_files":{p.relative_to(ROOT).as_posix():digest(p) for p in sorted((ROOT/"evaluation/review-packet").rglob("*")) if p.is_file()}})
    return report
