"""Keep M5 technical validation separate from model/human quality measurements."""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

from check_milestones import run_suite
from data_tools.validate_dataset import validate
from evaluation.common import timestamp, digest, read_json, write_json


def main():
    suites = [run_suite("tests"),run_suite("data_tools")]
    dataset = validate(ROOT/"data/generated/v1")
    syntax = subprocess.run([sys.executable,"-m","compileall","-q","app","evaluation"],cwd=ROOT,capture_output=True,text=True)
    record_path = "evaluation/results/m5/engine/validation-candidate-results.jsonl"
    replay = subprocess.run([sys.executable,"-m","evaluation","replay",record_path,"--id","c_818729a41b1049b0"],cwd=ROOT,capture_output=True,text=True)
    evidence = read_json(ROOT/"evaluation/results/m5/report.json")
    prior = read_json(ROOT/"evaluation/results/m4-checks.json")
    preserved = {p:digest(ROOT/p) == prior["source_sha256"][p] for p in ("app/schemas.py","app/engine/evaluate.py","app/extraction/service.py","app/extraction/providers.py","app/extraction/validation.py","app/extraction/prompt.py","app/static/workspace.js")}
    passed = all(s["passed"] for s in suites) and not dataset["errors"] and syntax.returncode == 0 and replay.returncode == 0 and evidence["technical_regression_passed"] and all(preserved.values())
    sources = {p.relative_to(ROOT).as_posix():digest(p) for folder in ("evaluation","app","tests","scripts") for p in sorted((ROOT/folder).rglob("*.py")) if "results" not in p.parts}
    result = {"checked_at":timestamp(),"passed":passed,"suites":suites,"dataset_validation":dataset,
              "compile_check":{"returncode":syntax.returncode,"log":syntax.stdout+syntax.stderr},
              "saved_witness_cli_replay":{"returncode":replay.returncode,"log":replay.stdout+replay.stderr},
              "reused_core_unchanged":preserved,"report_sha256":digest(ROOT/"evaluation/results/m5/report.json"),
              "source_sha256":sources,"note":"Test identities/fixtures are not real model observations, reviewers or user sessions; M5 quality gates remain pending as stated in report.json"}
    write_json(ROOT/"evaluation/results/m5-checks.json",result)
    print(json.dumps({"passed":passed,"test_counts":[s["test_methods"] for s in suites],"dataset_errors":dataset["errors"],"saved_witness_cli_replay":replay.returncode,"core_unchanged":all(preserved.values())},indent=2))
    return 0 if passed else 1


if __name__ == "__main__": raise SystemExit(main())
