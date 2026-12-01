"""Workspace 0.2 acceptance, preserving historical M4/M6/M7 artifacts."""
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app import APP_VERSION
from app.services.bundles import replay_bundle
from check_milestones import run_suite
from local_server import local_server
from evaluation.common import digest,read_json,timestamp,write_json


def main():
    suites=[run_suite("tests"),run_suite("data_tools")]
    syntax=subprocess.run(["node","--check","app/static/workspace.js"],cwd=ROOT,capture_output=True,text=True)
    out=ROOT/"evaluation/results/workspace-v2";out.mkdir(exist_ok=True,parents=True)
    with local_server() as url:
        env=os.environ.copy();env.update(PROMOTION_TEST_URL=url,PROMOTION_UI_ARTIFACT_DIR=str(out))
        dom_run=subprocess.run(["node","tests/workspace_dom.cjs"],cwd=ROOT,env=env,capture_output=True,text=True,encoding="utf-8",timeout=60)
    dom=read_json(out/"dom-checks.json") if dom_run.returncode==0 else None
    replays=[]
    if dom:
        for artifact in dom["artifacts"]:
            path=Path(artifact["path"])
            replays.append({"path":path.relative_to(ROOT).as_posix(),"sha256":digest(path),"result":replay_bundle(read_json(path))})
    baseline=read_json(ROOT/"evaluation/results/m6-checks.json")
    preserved={p:digest(ROOT/p)==baseline["source_sha256"][p] for p in baseline["source_sha256"] if p.startswith(("app/engine/","app/extraction/","app/verification/")) or p=="app/schemas.py"}
    passed=all(s["passed"] for s in suites) and syntax.returncode==0 and dom_run.returncode==0 and bool(replays) and all(r["result"]["matched"] for r in replays) and all(preserved.values())
    result={"checked_at":timestamp(),"app_version":APP_VERSION,"passed":passed,"suites":suites,"frontend_syntax_passed":syntax.returncode==0,
            "dom_scenarios":dom["scenarios"] if dom else None,"dom_log":dom_run.stderr,"http_requests":dom["http_requests"] if dom else None,
            "bundle_replays":replays,"core_preserved":preserved,"browser_rendering_verified":False,"reason":"Browser access host unavailable; native approval already timed out; no alternate browser automation used",
            "real_model_calls":0,"source_sha256":{p.relative_to(ROOT).as_posix():digest(p) for folder in ("app","tests","scripts") for p in sorted((ROOT/folder).rglob("*")) if p.is_file() and "__pycache__" not in p.parts}}
    write_json(ROOT/"evaluation/results/workspace-v2-checks.json",result)
    print(json.dumps({"passed":passed,"tests":[s["test_methods"] for s in suites],"dom_scenarios":result["dom_scenarios"],"core_unchanged":all(preserved.values()),"replays":len(replays),"dom_error":dom_run.stderr if not dom else None},indent=2))
    return 0 if passed else 1


if __name__=="__main__":raise SystemExit(main())
