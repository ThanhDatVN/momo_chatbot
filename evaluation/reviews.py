"""Audit declared review evidence; never grant review or invent a reviewer."""
from collections import Counter
from pathlib import Path
from datetime import datetime

from app.schemas import PromotionSpec, Transaction
from evaluation.common import ROOT, digest, read_json, rows, timestamp, write_json


def audit_reviews():
    queue = rows(ROOT/"data/public-review-queue.jsonl")
    files, usable, rejected = [], [], []
    for path in sorted((ROOT/"data/review").glob("*.json")):
        if "template" in path.name:
            continue
        value = read_json(path)
        reasons = []
        if value.get("review_status") not in {"reviewed", "approved"}:
            reasons.append("review_not_complete")
        if not isinstance(value.get("reviewer"), str) or not value["reviewer"].strip():
            reasons.append("reviewer_missing")
        if not value.get("review_scope") or value.get("origin") not in {"human_authored_synthetic", "public_reviewed", "user_supplied_reviewed"}:
            reasons.append("review_scope_or_origin_missing")
        try:
            reviewed_at = datetime.fromisoformat(value.get("reviewed_at") or "")
            if reviewed_at.utcoffset() is None:
                reasons.append("review_date_timezone_missing")
            PromotionSpec.model_validate(value.get("spec"))
            cases = value.get("cases", [])
            if not cases:
                reasons.append("no_cases")
            for case in cases:
                Transaction.model_validate(case["transaction"])
                if case.get("review_status") not in {"reviewed", "approved"} or not case.get("manual_calculation_or_reason"):
                    reasons.append("case_not_independently_reviewed")
                expected = case["expected"]
                if expected["decision"] not in {"eligible", "ineligible", "indeterminate", "unsupported"}:
                    reasons.append("expected_decision_missing")
                reward = expected["reward_vnd"]
                if expected["decision"] in {"indeterminate", "unsupported"}:
                    if reward is not None:
                        reasons.append("unknown_reward_must_be_null")
                elif type(reward) is not int or reward < 0:
                    reasons.append("expected_reward_invalid")
                elif expected["decision"] == "ineligible" and reward != 0:
                    reasons.append("ineligible_reward_must_be_zero")
        except (ValueError, KeyError, TypeError):
            reasons.append("invalid_reviewed_case_contract")
        item = {"path": path.relative_to(ROOT).as_posix(), "sha256": digest(path), "issues": sorted(set(reasons))}
        files.append(item)
        (rejected if reasons else usable).append(item)
    approved_public = [r["id"] for r in queue if r["review"].get("status") in {"reviewed", "approved"}
                       and r["review"].get("reviewer") and r["review"].get("field_reviews")]
    return {"checked_at": timestamp(), "independent_files": files, "usable_declared_review_files": usable,
            "rejected_review_files": rejected, "public_queue_statuses": dict(Counter(r["review"]["status"] for r in queue)),
            "public_review_records_with_evidence": approved_public, "fresh_holdout_count": 0,
            "note": "Metadata audit is not identity authentication or approval. No file is promoted by this evaluator. No fresh holdout was supplied."}


def prepare_review_packet(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    queue = rows(ROOT/"data/public-review-queue.jsonl")
    public = [{"task_id": r["id"], "source_id": r["source_id"], "source_url": r["source_url"],
               "questions": r["questions"], "draft_policy_ids": r.get("draft_policy_ids", []),
               "review_status": "pending", "reviewer": None, "reviewed_at": None, "field_reviews": [],
               "instructions": "Open original source, supply permitted text/quotes and field review; summaries/HTML retrieval dates are not business approval"} for r in queue]
    write_json(folder/"public-source-review.json", {"origin": "review_tasks_only_not_gold", "tasks": public})
    blank = read_json(ROOT/"data/review/independent-case-template.json")
    blank["cases"] = [{"id": f"r1_{index:02d}", "transaction": {},
                       "expected": {"decision": None, "reward_vnd": None}, "manual_calculation_or_reason": None,
                       "review_status": "pending"} for index in range(1, 26)]
    write_json(folder/"r1-25-blank-cases.json", blank)
    write_json(folder/"workflow-session-template.json", {"origin": "human_session_form_not_observation", "reviewer": None,
        "role": None, "case_id": None, "method": None, "order": None, "input_hash": None,
        "started_at": None, "elapsed_seconds": None, "fields_changed": None, "confirmations": None,
        "completed": None, "limitations_understood": None, "notes": None})
    write_json(folder/"fresh-holdout-template.json", {"status":"not_supplied_not_sealed", "origin":None,
        "reviewer":None,"labelled_at":None,"sealed_at":None,"input_sha256":None,"labels_sha256":None,
        "instructions":"Create genuinely new cases, label without model/engine output, seal hashes before the first evaluation. Existing train/validation/test cannot be relabelled as unseen holdout.",
        "cases":[]})
    return {"pending_public_tasks": len(public), "blank_independent_cases": 25, "created_gold_labels": 0,
            "reviewer_identities_created": 0, "folder": folder.relative_to(ROOT).as_posix() if folder.is_relative_to(ROOT) else str(folder)}
