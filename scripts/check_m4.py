"""M4 acceptance: Python regression + DOM actions against a real disposable HTTP server."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.services.bundles import replay_bundle  # noqa: E402
from check_milestones import run_suite  # noqa: E402
from local_server import local_server  # noqa: E402


def main():
    checks = [run_suite("tests"), run_suite("data_tools")]
    syntax = subprocess.run(["node", "--check", "app/static/workspace.js"], cwd=ROOT, capture_output=True, text=True)
    output = ROOT/"evaluation/results/m4"
    output.mkdir(parents=True, exist_ok=True)
    with local_server() as url:
        environment = os.environ.copy()
        environment.update(PROMOTION_TEST_URL=url, PROMOTION_UI_ARTIFACT_DIR=str(output))
        dom_run = subprocess.run(["node", "tests/workspace_dom.cjs"], cwd=ROOT, env=environment,
            capture_output=True, text=True, encoding="utf-8", timeout=90)
    dom = json.loads((output/"dom-checks.json").read_text(encoding="utf-8")) if dom_run.returncode == 0 else None
    bundles = {}
    if dom:
        for artifact in dom["artifacts"]:
            path = Path(artifact["path"])
            replay = replay_bundle(json.loads(path.read_text(encoding="utf-8")))
            bundles[artifact["name"]] = {"path": path.relative_to(ROOT).as_posix(), "status": artifact["status"],
                "stale": artifact["stale"], "replay": replay, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    passed = all(c["passed"] for c in checks) and syntax.returncode == 0 and dom_run.returncode == 0 and bool(bundles) and all(b["replay"]["matched"] for b in bundles.values())
    prior = json.loads((ROOT/"evaluation/results/m3-checks.json").read_text(encoding="utf-8"))
    unchanged = {p: hashlib.sha256((ROOT/p).read_bytes()).hexdigest() == prior["source_sha256"][p]
        for p in ("app/schemas.py", "app/engine/evaluate.py", "app/extraction/service.py", "app/extraction/providers.py", "app/extraction/prompt.py", "app/extraction/validation.py")}
    passed &= all(unchanged.values())
    sources = [p for folder in ("app", "tests", "scripts", "examples", "schemas")
        for p in (ROOT/folder).rglob("*") if p.suffix in {".py", ".js", ".cjs", ".css", ".html", ".json"}]
    sources.extend(ROOT/p for p in ("requirements.lock", "package.json", "package-lock.json", "Dockerfile"))
    report = {"report_version": "m4-workspace-0.1", "checked_at": datetime.now(timezone(timedelta(hours=7))).isoformat(),
        "automated_checks_passed": bool(passed), "checks": checks,
        "frontend_syntax": {"passed": syntax.returncode == 0, "log": syntax.stdout+syntax.stderr},
        "dom_integration": {"passed": dom_run.returncode == 0, "kind": "jsdom DOM with actual localhost HTTP, not a rendering browser",
                            "scenarios": dom["scenarios"] if dom else {}, "log": dom_run.stderr,
                            "http_requests": dom["http_requests"] if dom else 0},
        "bundles": bundles, "reused_core_modules_unchanged": unchanged,
        "real_model_extraction_calls": 0, "actual_api_charge_microusd": 0,
        "browser_qa": {"verified": False, "session_observation": "Browser access host unavailable; Windows Computer Use app approval timed out",
                       "note": "DOM checks do not verify rendered layout, real-browser download behavior or visual accessibility"},
        "deployment": {"public_url": None, "modal_module": importlib.util.find_spec("modal") is not None,
            "modal_cli": shutil.which("modal") is not None, "modal_profile_present": (Path.home()/".modal.toml").is_file(),
            "modal_env_credentials_present": bool(os.getenv("MODAL_TOKEN_ID") and os.getenv("MODAL_TOKEN_SECRET")),
            "sites_runtime": "Cloudflare Worker cannot host the existing Python backend; no partial static deployment created"},
        "milestones": {"M1": "WAITING_REVIEW", "M3": "DONE_INTEGRATION_TEST_DOUBLE", "M4": "DONE_LOCAL_DOM_INTEGRATION" if passed else "IN_PROGRESS"},
        "limitations": ["Samples are curated synthetic/manual proposals, not AI output; real-provider extraction remains unmeasured",
                        "Browser rendering QA and external-user usability are not yet verified",
                        "No public deploy or cloud durability has been verified; local SQLite persistence was tested",
                        "R1/R2 remain pending; no policy is approved for real MoMo issuance"],
        "source_sha256": {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(sources)}}
    path = ROOT/"evaluation/results/m4-checks.json"
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(json.dumps({"passed": bool(passed), "test_methods": [c["test_methods"] for c in checks],
        "dom_scenarios": dom["scenarios"] if dom else None, "bundles_replayed": len(bundles),
        "browser_qa_verified": False, "public_url": None, "report": path.relative_to(ROOT).as_posix()}, indent=2))
    if not passed and dom_run.stderr:
        print(dom_run.stderr)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
