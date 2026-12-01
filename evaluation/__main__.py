import argparse
import json
from pathlib import Path

from evaluation.common import ROOT, read_json, rows
from evaluation.engine_eval import replay_record
from evaluation.runner import run
from evaluation.reviews import audit_reviews, prepare_review_packet


def main():
    parser = argparse.ArgumentParser(description="Measured M5 evaluation; never promotes reviews or treats test as unseen holdout")
    sub = parser.add_subparsers(dest="command",required=True)
    execute = sub.add_parser("run")
    execute.add_argument("--output",type=Path,default=ROOT/"evaluation/results/m5")
    execute.add_argument("--splits",nargs="+",choices=("train","validation","test"),default=["train","validation","test"])
    execute.add_argument("--run-model",action="store_true",help="Use configured REAL provider and shared global 5 USD ledger; no fake fallback")
    execute.add_argument("--model-limit",type=int,default=12)
    execute.add_argument("--baseline-count",type=int,default=12)
    execute.add_argument("--baseline-responses",type=Path)
    execute.add_argument("--workflow-sessions",type=Path,help="JSONL real human session records; blank forms/test doubles are rejected")
    execute.add_argument("--reuse-engine",action="store_true",help="Reuse measured records only when engine/probe/options versions match")
    sub.add_parser("prepare-review")
    replay = sub.add_parser("replay")
    replay.add_argument("records",type=Path)
    replay.add_argument("--id",required=True)
    args = parser.parse_args()
    if args.command == "prepare-review":
        print(json.dumps({"audit":audit_reviews(),"packet":prepare_review_packet(ROOT/"evaluation/review-packet")},indent=2))
        return 0
    if args.command == "replay":
        record = next(r for r in rows(args.records) if r["id"] == args.id)
        result = replay_record(record)
        print(json.dumps(result,indent=2)); return 0 if result["matched"] else 1
    if not 1 <= args.model_limit <= 30 or not 1 <= args.baseline_count <= 30:
        parser.error("model-limit and baseline-count must be between 1 and 30")
    report = run(args.output,splits=args.splits,run_model=args.run_model,model_limit=args.model_limit,
                 baseline_count=args.baseline_count,reuse_engine=args.reuse_engine,baseline_responses=args.baseline_responses,
                 workflow_sessions=args.workflow_sessions,
                 progress=lambda v:print(json.dumps({"progress":v}),flush=True))
    print(json.dumps({"technical_regression_passed":report["technical_regression_passed"],"milestone_status":report["milestone_status"],
        "engine_search":report["groups"]["synthetic_regression"]["aggregate"],"model_measurements":report["model_and_effort_measurements"],
        "report":str(args.output/"report.json")},indent=2))
    return 0 if report["technical_regression_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
