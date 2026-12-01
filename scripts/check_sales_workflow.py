"""S0/S1 evidence on disposable DB/HTTP; never restarts or writes the user's server."""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from datetime import datetime, timezone, timedelta

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from local_server import local_server
from check_milestones import run_suite
from app.extraction.providers import probe_availability

OUT=ROOT/"evaluation/results/sales-workflow"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    user_files=[ROOT/".runtime"/name for name in ("promotion.sqlite3","promotion.sqlite3-wal","local-server.json")]
    before={p.name:sha(p) for p in user_files}
    prepare=subprocess.run([sys.executable,"scripts/prepare_sales_s1_review.py"],cwd=ROOT,capture_output=True,text=True,encoding="utf-8")
    probes=asyncio.run(probe_availability())
    # app.main has a module-level application. Override its DB BEFORE any test import.
    with tempfile.TemporaryDirectory() as temp:
        old_env={k:os.environ.get(k) for k in ("PROMOTION_DB","PROMOTION_PROVIDER","PROMOTION_OLLAMA_MODEL")}
        os.environ.update(PROMOTION_DB=str(Path(temp)/"module-import.sqlite3"),PROMOTION_PROVIDER="ollama")
        os.environ.pop("PROMOTION_OLLAMA_MODEL",None)
        try:
            suites=[run_suite("tests"),run_suite("data_tools")]
            validator=subprocess.run([sys.executable,"data_tools/validate_sales_starter.py"],cwd=ROOT,capture_output=True,text=True,encoding="utf-8")
            syntax=[]
            for file in ("app/static/sales-import.js","app/static/sales.js"):
                p=subprocess.run(["node","--check",file],cwd=ROOT,capture_output=True,text=True)
                syntax.append({"file":file,"passed":p.returncode==0,"error":p.stderr})
            dom=[]
            with local_server() as url:
                env=os.environ.copy();env.update(PROMOTION_TEST_URL=url,PROMOTION_UI_ARTIFACT_DIR=str(OUT))
                for script in ("tests/sales_import_dom.cjs","tests/sales_dom.cjs"):
                    p=subprocess.run(["node",script],cwd=ROOT,env=env,capture_output=True,text=True,encoding="utf-8",timeout=60)
                    dom.append({"command":"node "+script,"passed":p.returncode==0,"stdout":p.stdout,"stderr":p.stderr})
        finally:
            for k,v in old_env.items():
                if v is None:os.environ.pop(k,None)
                else:os.environ[k]=v
    core_baseline=json.loads((ROOT/"evaluation/results/m6-checks.json").read_text(encoding="utf-8"))
    core={path:sha(ROOT/path)==h for path,h in core_baseline["source_sha256"].items()
          if path.startswith(("app/engine/","app/verification/","app/extraction/")) or path=="app/schemas.py"}
    after={p.name:sha(p) for p in user_files}
    coverage=json.loads((ROOT/"evaluation/sales-workflow/coverage.json").read_text(encoding="utf-8"))
    review=json.loads((ROOT/"evaluation/sales-workflow/review-packet.json").read_text(encoding="utf-8"))
    result={"checked_at":datetime.now(timezone(timedelta(hours=7))).isoformat(),"milestone":"1/S0-S1",
        "passed":prepare.returncode==0 and all(s["passed"] for s in suites+syntax+dom) and validator.returncode==0 and all(core.values()) and before==after,
        "suites":suites,"syntax":syntax,"dom":dom,"starter_validation":{"passed":validator.returncode==0,"stdout":validator.stdout,"stderr":validator.stderr},
        "coverage_counts":coverage["counts"],"human_approved_records":review["human_approved_records"],
        "promotion_core_preserved":core,"user_files_before":before,"user_files_after":after,"user_files_unchanged":before==after,
        "dependencies":{"provider":probes,"hosting":"NOT_DEPLOYED: no verified public URL/auth; use deploy runbook at S6",
            "browser":"NOT_VISUALLY_TESTED_THIS_MILESTONE: jsdom is not browser rendering",
            "reviewer":"PENDING: no person/review time assigned; 45 source tasks + 36 coverage reviews"},
        "real_model_calls":0,"actual_api_charge_microusd":0,
        "limits":["Technical S0/S1 acceptance only; 36 behavior cases remain unimplemented on 0.2",
            "No human review, fresh holdout, model quality, visual browser QA or public hosting evidence",
            "Importer creates a new synthetic shop only; no real shop export adapter or derived records import",
            "Old 0.1 workspace remains usable; explicit migration freezes legacy mutation routes pending S2-S4"],
        "source_sha256":{p.relative_to(ROOT).as_posix():sha(p) for folder in ("app","tests","scripts") for p in sorted((ROOT/folder).rglob("*")) if p.is_file() and "__pycache__" not in p.parts}}
    (OUT/"s1-checks.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"passed":result["passed"],"test_counts":[s["test_methods"] for s in suites],
                      "dom_passed":[d["passed"] for d in dom],"user_files_unchanged":before==after,
                      "provider":probes,"evidence":"evaluation/results/sales-workflow/s1-checks.json"},indent=2))
    if not result["passed"]:
        for item in suites+dom:
            if not item["passed"]:print(item.get("log",item.get("stderr","")))
    return 0 if result["passed"] else 1


if __name__=="__main__":raise SystemExit(main())
