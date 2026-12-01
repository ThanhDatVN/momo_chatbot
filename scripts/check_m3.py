"""M3 acceptance: live availability probe + clearly labelled test-double integration."""
from __future__ import annotations

import asyncio
import copy
import hashlib
import json
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.extraction.models import ExtractionError, PROMPT_VERSION  # noqa: E402
from app.extraction.providers import probe_availability  # noqa: E402
from app.extraction.service import ExtractionService  # noqa: E402
from app.services.projects import ProjectService, ReviewError  # noqa: E402
from app.storage.sqlite import SQLiteStore  # noqa: E402
from app.verification import replay_report  # noqa: E402
from check_milestones import run_suite  # noqa: E402
from check_http import http_smoke  # noqa: E402
from tests.extraction_fakes import ScriptedBackend, source_text  # noqa: E402


async def acceptance(folder):
    records = {}
    for family in ("fixed", "percentage"):
        data = json.loads((ROOT / f"examples/{family}.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as temp:
            store = SQLiteStore(Path(temp) / "simulation.sqlite3")
            backend = ScriptedBackend()
            service = ProjectService(store, ExtractionService(backend, store))
            started = time.perf_counter_ns()
            project = service.create(text=source_text(data["reference"]), origin="synthetic")
            project.pop("project_token")  # Never export a live access token, even a simulated one.
            project = await service.extract(project["id"], expected_version=project["version"])
            pending = project["state"] == "needs_review" and project["active_reference_id"] is None
            project = await service.extract(project["id"], expected_version=project["version"])
            fields = copy.deepcopy(project["draft"]["fields"])
            for field in fields:
                field["reviewer_decision"] = "confirmed"
            project = service.edit(project["id"], expected_version=project["version"], fields=fields,
                                   actor="SIMULATED_USER_FOR_INTEGRATION_TEST")
            project = service.approve(project["id"], expected_version=project["version"],
                                      reviewer="SIMULATED_USER_FOR_INTEGRATION_TEST",
                                      limitations=["Synthetic test-double integration; no real human business review"])
            reference = copy.deepcopy(project["references"][0])
            result = service.run(project["id"], expected_version=project["version"], candidate=data["candidate"])
            reloaded = ProjectService(SQLiteStore(store.path)).view(project["id"])
            project = service.replace_source(project["id"], expected_version=reloaded["version"],
                text=source_text(data["reference"]) + "\nNew source version.", origin="synthetic", actor="SIMULATED_USER_FOR_INTEGRATION_TEST")
            saved = service.get_run(project["id"], result["run_id"])
            artifact = {"kind": "test_double_integration_not_model_result", "model_result": False,
                        "pending_before_user_action": pending, "reference": reference,
                        "receipts": reloaded["receipts"], "run": saved,
                        "reference_unchanged_after_source_change": project["references"][0] == reference,
                        "cache_hit_on_second_extract": reloaded["receipts"][-1]["cache_hit"],
                        "simulated_ledger": store.budget(), "replay": replay_report(saved["report"]).model_dump(),
                        "measured_integration_latency_ms": (time.perf_counter_ns()-started)//1_000_000,
                        "token_counts_note": "Scripted 50 input/100 output per attempt, NOT measured model tokens"}
            path = folder / f"{family}-workflow.json"
            path.write_text(json.dumps(artifact, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
            records[family] = {"passed": pending and saved["stale"] and artifact["reference_unchanged_after_source_change"] and
                               artifact["cache_hit_on_second_extract"] and artifact["replay"]["matched"],
                               "artifact": path.relative_to(ROOT).as_posix(), "measured_latency_ms": artifact["measured_integration_latency_ms"],
                               "model_result": False, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}

    spec = json.loads((ROOT / "examples/fixed.json").read_text(encoding="utf-8"))["reference"]
    def missing(data, count):
        data["fields"] = [f for f in data["fields"] if f["path"] != "min_amount_vnd"]
        return data
    def wrong_quote(data, count):
        data["fields"][0]["evidence"][0]["quote"] = "Invented quote"
        return data
    def repair_once(data, count):
        return wrong_quote(data, count) if count == 1 else data
    scenarios = {"missing": ScriptedBackend(missing), "bad-evidence": ScriptedBackend(wrong_quote),
                 "repair": ScriptedBackend(repair_once),
                 "provider-error": ScriptedBackend(failures=[ExtractionError("provider_unavailable", retryable=True)]*2)}
    for name, backend in scenarios.items():
        with tempfile.TemporaryDirectory() as temp:
            store = SQLiteStore(Path(temp) / "simulation.sqlite3")
            service = ProjectService(store, ExtractionService(backend, store))
            project = service.create(text=source_text(spec), origin="synthetic")
            project.pop("project_token")
            started = time.perf_counter_ns()
            try:
                project = await service.extract(project["id"], expected_version=project["version"])
                artifact = {"draft": project["draft"], "receipts": project["receipts"]}
                if name == "missing":
                    field = next(f for f in project["draft"]["fields"] if f["path"] == "min_amount_vnd")
                    passed = field["value"] is None and field["semantic_status"] == "not_stated" and project["active_reference_id"] is None
                else:
                    passed = name == "repair" and len(project["receipts"][0]["calls"]) == 2
            except ExtractionError as exc:
                artifact = {"error": exc.code, "calls": [c.model_dump() for c in exc.calls],
                            "project_state_preserved": service.view(project["id"])["draft"] is None}
                passed = name in {"bad-evidence", "provider-error"} and len(exc.calls) == 2 and artifact["project_state_preserved"]
            artifact.update(kind="test_double_integration_not_model_result", model_result=False,
                            measured_latency_ms=(time.perf_counter_ns()-started)//1_000_000,
                            token_counts_note="Scripted fixture counts, not actual model usage", simulated_ledger=store.budget())
            path = folder / f"{name}.json"
            path.write_text(json.dumps(artifact, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
            records[name] = {"passed": passed, "artifact": path.relative_to(ROOT).as_posix(), "model_result": False,
                             "measured_latency_ms": artifact["measured_latency_ms"], "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    return records


def main():
    checks = [run_suite("tests"), run_suite("data_tools")]
    availability = asyncio.run(probe_availability())  # Only /api/tags; no paid requests or model download.
    folder = ROOT / "evaluation/results/m3"
    folder.mkdir(parents=True, exist_ok=True)
    cases = asyncio.run(acceptance(folder))
    smoke = http_smoke()
    passed = all(c["passed"] for c in checks) and all(c["passed"] for c in cases.values()) and smoke["passed"]
    sources = [p for directory in ("app", "tests", "scripts", "examples", "schemas")
               for p in (ROOT/directory).rglob("*") if p.suffix in {".py", ".json"}]
    sources.append(ROOT/"requirements.lock")
    report = {"report_version": "m3-integration-0.1", "checked_at": datetime.now(timezone(timedelta(hours=7))).isoformat(),
              "prompt_version": PROMPT_VERSION, "automated_checks_passed": passed,
              "milestones": {"M0": "DONE", "M1": "WAITING_REVIEW", "M2": "DONE", "M3": "DONE_INTEGRATION_TEST_DOUBLE" if passed else "IN_PROGRESS"},
              "provider_availability_measured": availability, "real_model_extraction_calls": 0,
              "actual_api_charge_this_run_microusd": 0, "api_budget_limit_microusd": 5_000_000,
              "checks": checks, "acceptance": cases, "http_smoke": smoke,
              "r1": {"status": "WAITING_REVIEW", "independent_files": [p.name for p in (ROOT/"data/review").glob("*.json") if p.name != "independent-case-template.json"]},
              "limitations": ["Provider availability is measured; extraction and user approvals in artifacts are simulated integration fixtures",
                              "Latency is measured on this machine for integration, not real model latency",
                              "Token counts in test-double receipts are scripted; no model accuracy, cost-per-workflow or throughput measured",
                              "No real public policy or R1 review was approved; independent human business review remains pending",
                              "Global budget guard depends on all instances sharing the same durable SQLite file and verified provider prices",
                              "Browser rendering QA, production hosting and provider/model evaluation remain open; local workspace evidence uses scripts/check_m4.py"],
              "source_sha256": {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(sources)}}
    output = ROOT/"evaluation/results/m3-checks.json"
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(json.dumps({"passed": passed, "test_methods": [c["test_methods"] for c in checks], "acceptance": {k:v["passed"] for k,v in cases.items()},
                      "provider_availability": availability, "real_model_calls": 0, "api_charge_microusd": 0,
                      "report": output.relative_to(ROOT).as_posix()}, indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
