"""Reproducible synthetic M2 acceptance, full regression logs and self-contained reports."""
from __future__ import annotations

import copy
import hashlib
import json
import platform
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.schemas import PromotionSpec, SCHEMA_VERSION  # noqa: E402
from app.engine import ENGINE_VERSION  # noqa: E402
from app.verification import SyntheticScope, replay_report, verify  # noqa: E402
from app.verification.__main__ import write_json  # noqa: E402
from app.verification.models import PROBE_VERSION  # noqa: E402
from check_milestones import run_suite  # noqa: E402


def main():
    checks = [run_suite("tests"), run_suite("data_tools")]
    folder = ROOT / "evaluation/results/m2"
    folder.mkdir(parents=True, exist_ok=True)
    results = {}
    accepted = all(c["passed"] for c in checks)

    def record(name, reference, candidate, expected, *, unapproved=False, corrected=False, **kwargs):
        nonlocal accepted
        parsed = PromotionSpec.model_validate(reference)
        scope = None if unapproved else SyntheticScope(
            reference_hash=parsed.content_hash(), candidate_version="synthetic-candidate-v2" if corrected else "synthetic-candidate-v1",
            limitations=["Technical acceptance fixture; not independently human reviewed"],
        )
        report = verify(parsed, candidate, scope=scope, **kwargs)
        path = folder / f"{name}.json"
        write_json(path, report)
        # Read the saved artifact, rather than replaying just the in-memory object.
        replay = None if report.status == "blocked" else replay_report(json.loads(path.read_text(encoding="utf-8")))
        passed = report.status == expected and (replay is None or replay.matched)
        accepted &= passed
        results[name] = {"report": path.relative_to(ROOT).as_posix(), "passed": passed,
                         "expected_status": expected, "actual_status": report.status,
                         "stop_reason": report.stop_reason, "coverage": report.coverage.model_dump(),
                         "witnesses": len(report.witness_ids), "replay": replay.model_dump() if replay else None,
                         "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}

    for family in ("fixed", "percentage"):
        # Do not pass the fixture's example transaction or any expected/witness data to M2.
        data = json.loads((ROOT / f"examples/{family}.json").read_text(encoding="utf-8"))
        record(family, data["reference"], data["candidate"], "mismatch_found")
        record(family + "-corrected", data["reference"], copy.deepcopy(data["reference"]),
               "no_mismatch_found_in_scope", corrected=True)
    fixed = json.loads((ROOT / "examples/fixed.json").read_text(encoding="utf-8"))["reference"]
    percentage = json.loads((ROOT / "examples/percentage.json").read_text(encoding="utf-8"))["reference"]
    control = fixed | {"funding_sources": ["wallet", "bank"]}
    record("equivalent-control", control, control | {"funding_sources": ["bank", "wallet"]}, "no_mismatch_found_in_scope")
    record("unknown-rounding", percentage, percentage | {"rounding": None}, "inconclusive")
    record("required-unknown", fixed, fixed, "inconclusive", additional_required=[{}])
    record("unapproved", fixed, fixed, "blocked", unapproved=True)
    record("case-limit", fixed, fixed, "inconclusive", options={"max_cases": 1})

    old = json.loads((ROOT / "evaluation/results/m0-m1-checks.json").read_text(encoding="utf-8"))
    reused_paths = ["app/schemas.py", "app/engine/evaluate.py", "app/engine/__init__.py", "app/cli.py"]
    reused = {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() == old["source_sha256"][p] for p in reused_paths}
    accepted &= all(reused.values())
    sources = [p for directory in ("app", "tests", "scripts", "examples", "schemas")
               for p in (ROOT / directory).rglob("*") if p.suffix in {".py", ".json"}]
    sources.append(ROOT / "requirements.lock")
    report = {
        "report_version": "m2-acceptance-0.1", "checked_at": datetime.now(timezone(timedelta(hours=7))).isoformat(),
        "python": platform.python_version(), "schema_version": SCHEMA_VERSION,
        "engine_version": ENGINE_VERSION, "probe_version": PROBE_VERSION,
        "automated_checks_passed": accepted,
        "milestones": {"M0": "DONE", "M1": "WAITING_REVIEW", "M2": "DONE" if accepted else "IN_PROGRESS"},
        "r1": {"independent_case_files": [p.relative_to(ROOT).as_posix() for p in (ROOT / "data/review").glob("*.json")
                                          if p.name != "independent-case-template.json"],
               "status": "WAITING_REVIEW",
               "note": "Inspect any listed independent files for real human review; this runner never grants approval"},
        "checks": checks, "acceptance": results, "reused_m0_m1_files_unchanged": reused,
        "limitations": [
            "Synthetic acceptance only; M1 R1 human review is still pending",
            "Selected finite probes do not establish whole-domain equivalence or production safety",
            "Totals are all comparable-scenario deltas, with required/diagnostic subtotals; not projected financial losses",
            "Report hashes support consistency/replay, not authenticity or a human approval signature",
            "M3 extraction/approval, persistence, UI and deployment remain outside this milestone",
        ],
        "source_sha256": {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(sources)},
    }
    output = ROOT / "evaluation/results/m2-checks.json"
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"automated_checks_passed": accepted, "test_methods": [c["test_methods"] for c in checks],
                      "acceptance": {name: value["actual_status"] for name, value in results.items()},
                      "report": output.relative_to(ROOT).as_posix(), "milestones": report["milestones"]}, indent=2))
    return 0 if accepted else 1


if __name__ == "__main__":
    raise SystemExit(main())
