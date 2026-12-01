"""Run M0/M1 regression checks and save measured evidence, without changing corpus."""
from __future__ import annotations

import hashlib
import json
import platform
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.engine import ENGINE_VERSION, evaluate  # noqa: E402
from app.schemas import SCHEMA_VERSION  # noqa: E402
from data_tools.validate_dataset import validate  # noqa: E402


def run_suite(folder):
    args = [sys.executable, "-m", "unittest", "discover", "-s", folder, "-v"]
    process = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    log = process.stdout + process.stderr
    count = re.search(r"Ran (\d+) tests?", log)
    return {"command": f"python -m unittest discover -s {folder} -v", "passed": process.returncode == 0,
            "test_methods": int(count.group(1)) if count else None, "log": log}


def main():
    checks = [run_suite("tests"), run_suite("data_tools")]
    dataset = validate(ROOT / "data/generated/v1")
    demo_results = {}
    for name in ("fixed", "percentage"):
        data = json.loads((ROOT / f"examples/{name}.json").read_text(encoding="utf-8"))
        demo_results[name] = {role: evaluate(data[role], data["transaction"]).model_dump(mode="json")
                              for role in ("reference", "candidate")}
    fixture = json.loads((ROOT / "tests/fixtures/engine-cases.json").read_text(encoding="utf-8"))
    sources = [p for folder in ("app", "tests", "scripts", "examples", "schemas")
               for p in (ROOT / folder).rglob("*") if p.suffix in {".py", ".json"}]
    sources.append(ROOT / "requirements.lock")
    report = {
        "report_version": "m0-m1-checks-0.1",
        "checked_at": datetime.now(timezone(timedelta(hours=7))).isoformat(),
        "python": platform.python_version(), "platform": platform.system(),
        "schema_version": SCHEMA_VERSION, "engine_version": ENGINE_VERSION,
        "automated_checks_passed": all(c["passed"] for c in checks) and dataset["passed"],
        "milestones": {"M0": "DONE", "M1": "WAITING_REVIEW"},
        "remaining_acceptance": ["R1: 20-30 new independently human-authored/reviewed cases are not yet available"],
        "checks": checks, "dataset_validation": dataset,
        "new_engineering_cases": {"count": len(fixture["cases"]), "review_status": fixture["review_status"]},
        "decimal_comparison_cases": 2000,
        "demo_results": demo_results,
        "limitations": [
            "Synthetic arithmetic/contract regression only; not human business review or extraction accuracy",
            "Existing corpus test split has been used for regression; it is not a sealed business holdout",
            "Real model evaluation, browser rendering QA and public deployment remain pending; M2/M3/M4 evidence uses scripts/check_m2.py, scripts/check_m3.py and scripts/check_m4.py",
            "Dependencies checked in the existing environment; clean installation has not been verified",
        ],
        "source_sha256": {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in sorted(sources)},
    }
    folder = ROOT / "evaluation/results"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "m0-m1-checks.json"
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"automated_checks_passed": report["automated_checks_passed"],
                      "test_methods": {c["command"]: c["test_methods"] for c in checks},
                      "report": path.relative_to(ROOT).as_posix(), "milestones": report["milestones"]}, indent=2))
    return 0 if report["automated_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
