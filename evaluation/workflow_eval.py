"""Real HTTP gating probes without creating reviewers or approving any policy/label."""
import time
import math
import statistics
from datetime import datetime

import httpx

from app.services.bundles import replay_bundle
from evaluation.common import read_json, latency, ratio
from scripts.local_server import local_server


def score_sessions(sessions):
    """Score supplied real sessions only; no inferred duration or correction counts."""
    accepted = []; rejected = []; seen = set()
    for index,row in enumerate(sessions):
        elapsed = row.get("elapsed_seconds")
        key = (row.get("case_id"),row.get("input_hash"),row.get("method"),row.get("reviewer"))
        try:
            date = datetime.fromisoformat(row.get("started_at") or "")
            valid = (row.get("origin") == "human_session" and isinstance(row.get("reviewer"),str) and row["reviewer"].strip()
                and row.get("method") in {"product_workflow","human_checklist","llm_free_reading"}
                and row.get("case_id") and isinstance(row.get("input_hash"),str) and len(row["input_hash"]) == 64
                and date.utcoffset() is not None and type(elapsed) in {int,float} and math.isfinite(elapsed) and elapsed >= 0
                and type(row.get("completed")) is bool and type(row.get("limitations_understood")) is bool
                and type(row.get("fields_changed")) is int and row["fields_changed"] >= 0
                and type(row.get("confirmations")) is int and row["confirmations"] >= 0)
            duplicate = key in seen
        except (TypeError, ValueError):
            valid = False; duplicate = False
        if not valid or duplicate:
            rejected.append({"row":index,"issue":"duplicate_session" if duplicate else "incomplete_real_session_metadata"})
            continue
        seen.add(key); accepted.append(row)
    groups = {}
    for method in ("product_workflow","human_checklist","llm_free_reading"):
        group = [r for r in accepted if r["method"] == method]
        groups[method] = {"sessions":len(group),"completion":ratio(sum(r["completed"] for r in group),len(group)),
            "elapsed_seconds_all_sessions": [r["elapsed_seconds"] for r in group],
            "median_elapsed_seconds":statistics.median(r["elapsed_seconds"] for r in group) if group else None,
            "fields_changed":sum(r["fields_changed"] for r in group) if group else None,
            "confirmations":sum(r["confirmations"] for r in group) if group else None}
    return {"status":"supplied_real_sessions" if accepted else "not_measured_no_real_sessions",
            "accepted_sessions":len(accepted),"methods":groups,"rejected":rejected,
            "note":"Human-declared timing/effort includes failures; not identity verification, field correctness, or a paired causal time-saving estimate"}


def evaluate_workflow(root):
    events = []; times = []
    with local_server() as url:
        with httpx.Client(base_url=url, trust_env=False, timeout=10) as client:
            for name in ("fixed", "percentage", "missing"):
                start = time.perf_counter_ns()
                created = client.post(f"/api/samples/{name}/projects", json={})
                created.raise_for_status()
                project = created.json(); headers = {"Authorization":"Bearer "+project["project_token"]}
                base = "/api/projects/"+project["id"]
                initialized = client.post(base+"/draft/initialize", headers=headers,
                    json={"expected_version":project["version"], "mode":"sample", "actor":"automated_m5_probe_not_reviewer"})
                initialized.raise_for_status(); project = initialized.json()
                # Deliberately no approval call or reviewer identity; verify the safety gate.
                blocked = client.post(base+"/runs", headers=headers,
                    json={"expected_version":project["version"], "candidate":__import__("json").loads(project["candidate_input"])})
                provider_error = client.post(base+"/extract", headers=headers, json={"expected_version":project["version"]})
                reloaded = client.get(base, headers=headers); reloaded.raise_for_status(); restored = reloaded.json()
                times.append(time.perf_counter_ns()-start)
                passed = blocked.status_code == 409 and provider_error.status_code == 503 and restored["draft"] == project["draft"] and not restored["references"]
                events.append({"sample":name, "passed":passed, "run_before_approval_http":blocked.status_code,
                               "provider_disabled_http":provider_error.status_code, "draft_preserved":restored["draft"] == project["draft"],
                               "new_approved_references":len(restored["references"]), "origin":"automated_gating_probe_not_user_trial"})
    historical = []
    for path in sorted((root/"evaluation/results/m4").glob("*.json")):
        bundle = read_json(path)
        if "bundle_version" in bundle:
            historical.append({"path":path.relative_to(root).as_posix(), "result":replay_bundle(bundle),
                               "origin":"historical_M4_synthetic_with_simulated_approvals_not_reviewed_gold"})
    return {"status":"structural_regression_measured_user_work_quality_not_measured", "http_gating_probes":events,
            "latency":latency(times), "historical_bundle_replay":historical,
            "human_task_completion":None, "human_review_time_seconds":None, "fields_corrected_by_real_users":None,
            "real_user_sessions":0, "reviewer_identities_created":0, "new_approved_reference_or_gold":0,
            "passed":all(e["passed"] for e in events) and all(r["result"]["matched"] for r in historical)}
