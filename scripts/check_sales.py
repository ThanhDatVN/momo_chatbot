"""Measured sales v0.3 acceptance over disposable local HTTP and synthetic records."""
import json
import os
from pathlib import Path
import subprocess
import sys
import argparse
import tempfile

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from check_milestones import run_suite
from local_server import local_server
from evaluation.common import read_json,write_json,timestamp,digest
from app import APP_VERSION


def run_checks():
    parser=argparse.ArgumentParser();parser.add_argument("--output-dir",type=Path);args=parser.parse_args()
    suites=[run_suite("tests"),run_suite("data_tools")]
    syntax=[]
    for file in ("app/static/sales.js","app/static/workspace.js"):
        p=subprocess.run(["node","--check",file],cwd=ROOT,capture_output=True,text=True)
        syntax.append({"file":file,"passed":p.returncode==0,"log":p.stderr})
    out=args.output_dir or ROOT/"evaluation/results/sales-v1";out.mkdir(parents=True,exist_ok=True)
    with local_server() as url:
        env=os.environ.copy();env.update(PROMOTION_TEST_URL=url,PROMOTION_UI_ARTIFACT_DIR=str(out))
        p=subprocess.run(["node","tests/sales_dom.cjs"],cwd=ROOT,env=env,capture_output=True,text=True,encoding="utf-8",timeout=60)
    dom=read_json(out/"sales-dom-checks.json") if p.returncode==0 else None
    baseline=read_json(ROOT/"evaluation/results/m6-checks.json")
    core={path:digest(ROOT/path)==h for path,h in baseline["source_sha256"].items() if path.startswith(("app/engine/","app/verification/","app/extraction/")) or path=="app/schemas.py"}
    result={"checked_at":timestamp(),"app_version":APP_VERSION,"ui_revision":"sales-experience-0.1","passed":all(s["passed"] for s in suites) and all(s["passed"] for s in syntax) and dom is not None and all(core.values()),
            "suites":suites,"syntax":syntax,"sales_dom":dom,"dom_error":p.stderr if not dom else None,
            "promotion_core_preserved":core,"real_model_calls":0,"actual_api_charge_microusd":0,
            "limits":["Synthetic automated acceptance, not real customers, model quality, browser rendering or external-user validation",
                      "No outbound channels, real stock reservation, payment, refund or delivery integration",
                      "Model free text still needs human review; server validates cited product IDs and uses catalog prices for orders",
                      "Public hosting and final submission package remain incomplete; old promotion package is superseded"],
            "source_sha256":{q.relative_to(ROOT).as_posix():digest(q) for folder in ("app","tests","scripts") for q in sorted((ROOT/folder).rglob("*")) if q.is_file() and "__pycache__" not in q.parts}}
    write_json(out/"sales-checks.json" if args.output_dir else ROOT/"evaluation/results/sales-v1-checks.json",result)
    print(json.dumps({"passed":result["passed"],"test_counts":[s["test_methods"] for s in suites],"sales_scenarios":dom["scenarios"] if dom else None,"dom_error":result["dom_error"],"core_preserved":all(core.values())},indent=2))
    return 0 if result["passed"] else 1


def main():
    with tempfile.TemporaryDirectory() as temp:
        previous=os.environ.get("PROMOTION_DB")
        ai_environment={name:os.environ.pop(name,None) for name in ('PROMOTION_SALES_AI_MODEL','PROMOTION_SALES_AI_DIGEST')}
        os.environ["PROMOTION_DB"]=str(Path(temp)/"bootstrap.sqlite3")
        try:return run_checks()
        finally:
            if previous is None:os.environ.pop("PROMOTION_DB",None)
            else:os.environ["PROMOTION_DB"]=previous
            for name,value in ai_environment.items():
                if value is not None:os.environ[name]=value


if __name__=="__main__":raise SystemExit(main())
