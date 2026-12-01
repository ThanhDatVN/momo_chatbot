"""Actual subprocess/restart/backup HTTP acceptance; cloud/user gates remain explicit."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

import httpx
from app.operations import backup_database
from app.services.bundles import replay_bundle
from app.storage.sqlite import SQLiteStore
from app.verification.models import content_hash
from evaluation.common import digest, timestamp, write_json


@contextmanager
def server(python, db, log, mode="main", *, crash=False):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1",0)); port = listener.getsockname()[1]
    env = os.environ.copy()
    env.update(PROMOTION_DB=str(db),PROMOTION_PROVIDER="ollama",PROMOTION_OPS_FIXTURE=mode,
               OPENAI_API_KEY="operations_canary_not_a_real_key")
    env.pop("PROMOTION_OLLAMA_MODEL",None)
    target = "app.main:app" if mode == "main" else "tests.operations_server:app"
    with log.open("a",encoding="utf-8") as stream:
        process = subprocess.Popen([str(python),"-m","uvicorn",target,"--host","127.0.0.1","--port",str(port),"--workers","1","--no-access-log"],
            cwd=ROOT,env=env,stdout=stream,stderr=stream,creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        url = f"http://127.0.0.1:{port}"
        try:
            with httpx.Client(base_url=url,timeout=10,trust_env=False) as client:
                for attempt in range(100):
                    if process.poll() is not None: raise RuntimeError("owned_acceptance_server_exited")
                    try:
                        if client.get("/ready").status_code == 200: break
                    except httpx.HTTPError: pass
                    time.sleep(.1)
                else: raise RuntimeError("owned_acceptance_server_not_ready")
                yield client
        finally:
            process.kill() if crash else process.terminate()
            try: process.wait(timeout=5)
            except subprocess.TimeoutExpired: process.kill(); process.wait(timeout=5)


def create(client, name, *, approve=False):
    result = client.post(f"/api/samples/{name}/projects",json={}); result.raise_for_status()
    p = result.json(); token = p.pop("project_token")
    base = "/api/projects/"+p["id"]; headers = {"Authorization":"Bearer "+token}
    def change(path,body,method="post"):
        nonlocal p
        response = getattr(client,method)(base+path,headers=headers,json={"expected_version":p["version"],**body})
        response.raise_for_status(); p = response.json(); return p
    actor = "automated_synthetic_ops_fixture_not_a_human_reviewer"
    change("/draft/initialize",{"mode":"sample","actor":actor})
    if approve:
        fields = p["draft"]["fields"]
        for f in fields: f["reviewer_decision"] = "confirmed"
        change("/draft",{"fields":fields,"actor":actor},"put")
        change("/approve",{"reviewer":actor,"limitations":["Automated synthetic operations fixture; no human or business review"],
                           "acknowledged_unresolved":p["draft"]["unresolved"]})
    return p,base,headers


def execute(python, output):
    output.mkdir(parents=True,exist_ok=True)
    flows = []; bundles = []; restored_cases = []; fault_results = []
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp); db = folder/"state.sqlite3"; log = folder/"requests.log"
        state = []
        with server(python,db,log,crash=True) as client:
            for name,expected in (("fixed","mismatch_found"),("percentage","mismatch_found"),("missing","inconclusive")):
                p,base,headers = create(client,name,approve=True)
                run = client.post(base+"/runs",headers=headers,json={"expected_version":p["version"],"candidate":json.loads(p["candidate_input"])})
                run.raise_for_status(); run = run.json(); p = run["project"]
                assert run["report"]["status"] == expected
                run_path = base+"/runs/"+run["run_id"]
                exported = client.get(run_path+"/export",headers=headers); exported.raise_for_status()
                bundle = exported.json(); replay = replay_bundle(bundle); assert replay["matched"]
                assert headers["Authorization"].removeprefix("Bearer ") not in exported.text
                path = output/(name+"-before-restart.json"); write_json(path,bundle)
                bundles.append({"path":path.relative_to(ROOT).as_posix(),"sha256":digest(path),"replay":replay})
                with httpx.Client(base_url=str(client.base_url),trust_env=False) as fresh:
                    unauthorized = fresh.get(run_path).status_code
                    authorized = fresh.get(run_path,headers=headers).status_code
                assert (unauthorized,authorized) == (404,200)
                state.append((base,headers,p,run_path,content_hash({k:v for k,v in bundle.items() if k not in {"exported_at","bundle_hash"}})))
                flows.append({"sample":name,"status":expected,"export_replay":replay["matched"],"fresh_client_without_token":unauthorized,"fresh_client_with_token":authorized,
                              "origin":"automated_synthetic_HTTP_session_not_external_person"})
            # Request data and credentials must never reach logs or responses.
            client.get("/health?token=operations_canary_not_a_real_key",headers={"Authorization":"Bearer operations_canary_not_a_real_key"})
        # The owned process was killed, not gracefully drained: acknowledged SQLite writes must survive.
        store = SQLiteStore(db)
        reservation = store.reserve(provider="test_double",model="restart_ledger_not_billed",model_result=False,prompt_hash="operations-fixture",maximum_microusd=1234)
        original_budget = store.budget()
        with server(python,db,log) as client:
            for base,headers,p,run_path,bundle_hash in state:
                recovered = client.get(base,headers=headers); recovered.raise_for_status(); assert recovered.json() == p
                bundle = client.get(run_path+"/export",headers=headers).json()
                assert content_hash({k:v for k,v in bundle.items() if k not in {"exported_at","bundle_hash"}}) == bundle_hash and replay_bundle(bundle)["matched"]
                restored_cases.append({"project_id":p["id"],"after_process_kill":True,"same_project":True,"same_immutable_export_payload":True,"report_access":True})
            backup = folder/"backup.sqlite3"; backup_info = backup_database(db,backup)
        restored = folder/"restored.sqlite3"; restore_info = backup_database(backup,restored)
        assert SQLiteStore(restored).budget() == original_budget
        with server(python,restored,log) as client:
            for base,headers,p,run_path,bundle_hash in state:
                assert client.get(base,headers=headers).json() == p
                bundle = client.get(run_path+"/export",headers=headers).json()
                assert content_hash({k:v for k,v in bundle.items() if k not in {"exported_at","bundle_hash"}}) == bundle_hash
        for mode,expected_http in (("timeout",504),("quota",429)):
            fault_db = folder/(mode+".sqlite3")
            with server(python,fault_db,log,mode=mode) as client:
                p,base,headers = create(client,"fixed")
                begin = time.perf_counter_ns()
                response = client.post(base+"/extract",headers=headers,json={"expected_version":p["version"]})
                elapsed_ms = (time.perf_counter_ns()-begin)/1_000_000
                assert response.status_code == expected_http
                assert client.get(base,headers=headers).json()["draft"] == p["draft"]
                calls = response.json()["detail"].get("calls",[])
                assert len(calls) == (2 if mode == "timeout" else 0)
                assert all(c["model_result"] is False for c in calls)
                fault_results.append({"fault":mode,"http":response.status_code,"code":response.json()["detail"]["code"],"attempts":len(calls),"elapsed_ms":elapsed_ms,
                                      "draft_preserved":True,"origin":"explicit_test_double_not_provider_result_or_billing"})
            budget_before = SQLiteStore(fault_db).budget()
            with server(python,fault_db,log,mode=mode) as client:
                assert client.get(base,headers=headers).json()["draft"] == p["draft"]
                assert SQLiteStore(fault_db).budget() == budget_before
        logs = log.read_text(encoding="utf-8")
        leaked = any(secret in logs for secret in ["operations_canary_not_a_real_key"]+[h["Authorization"].removeprefix("Bearer ") for _,h,_,_,_ in state])
        assert not leaked
        safe_events = [json.loads(line) for line in logs.splitlines() if line.startswith('{"event": "http_request"')]
        write_json(output/"safe-request-log.json",safe_events)
    return {"passed":True,"kind":"actual_local_subprocess_HTTP_process_kill_backup_restore_not_cloud_or_human_trial",
            "flows":flows,"process_restart_recovery":restored_cases,"backup":backup_info,"restore":restore_info,
            "ledger_preserved":True,"ledger_fixture_is_actual_billing":False,"provider_faults":fault_results,"log_secret_canary_leaked":leaked,
            "public_url":None,"cloud_restart_tested":False,"real_external_user_sessions":0,"real_model_calls":0,"actual_api_charge_microusd":0,
            "bundles":bundles}


def main():
    python = ROOT/".runtime/clean-venv/Scripts/python.exe"
    if not python.exists(): python = Path(sys.executable)
    checks = []
    for args in (("-m","pip","check"),("-m","unittest","discover","-s","tests","-v"),("-m","unittest","discover","-s","data_tools","-v")):
        result = subprocess.run([str(python),*args],cwd=ROOT,capture_output=True,text=True,encoding="utf-8")
        checks.append({"command":["clean-venv-python",*args],"passed":result.returncode == 0,"log":result.stdout+result.stderr})
    evidence = execute(python,ROOT/"evaluation/results/m6")
    evidence.update(checked_at=timestamp(),checks=checks,clean_venv=python != Path(sys.executable),requirements_lock_sha256=digest(ROOT/"requirements.lock"))
    evidence["passed"] &= all(c["passed"] for c in checks)
    evidence["source_sha256"] = {p.relative_to(ROOT).as_posix():digest(p) for folder in ("app","scripts","tests","deploy") for p in sorted((ROOT/folder).rglob("*")) if p.is_file() and "__pycache__" not in p.parts and not p.name.startswith(".env")}
    write_json(ROOT/"evaluation/results/m6-checks.json",evidence)
    print(json.dumps({"passed":evidence["passed"],"checks_passed":[c["passed"] for c in checks],"restart_projects":len(evidence["process_restart_recovery"]),"faults":evidence["provider_faults"],"public_url":None,"real_external_user_sessions":0},indent=2))
    return 0 if evidence["passed"] else 1


if __name__ == "__main__": raise SystemExit(main())
