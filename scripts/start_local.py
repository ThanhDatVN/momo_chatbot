"""Start/reuse the local user workspace without resetting its persistent data."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import httpx
from app import APP_VERSION


def main():
    runtime=ROOT/".runtime";runtime.mkdir(exist_ok=True)
    url="http://127.0.0.1:8000"
    with socket.socket() as listener:busy=listener.connect_ex(("127.0.0.1",8000))==0
    if busy:
        try:
            status=httpx.get(url+"/health",trust_env=False,timeout=2).json()
            if status.get("app_version")==APP_VERSION:
                print(json.dumps({"url":url,"existing_current_app":True}));return 0
        except (httpx.HTTPError,ValueError):pass
        print(json.dumps({"error":"port_8000_in_use","note":"An existing server was not stopped; inspect the owned PID before restarting"}));return 1
    python=ROOT/".runtime/clean-venv/Scripts/python.exe"
    if not python.is_file():python=Path(sys.executable)
    with (runtime/"workspace.stdout.log").open("a",encoding="utf-8") as out,(runtime/"workspace.stderr.log").open("a",encoding="utf-8") as err:
        child=subprocess.Popen([str(python),"-m","uvicorn","app.main:app","--host","127.0.0.1","--port","8000","--workers","1","--no-access-log"],cwd=ROOT,
            stdout=out,stderr=err,creationflags=subprocess.CREATE_NO_WINDOW if os.name=="nt" else 0)
    for attempt in range(100):
        if child.poll() is not None:raise RuntimeError("owned_local_server_exited")
        try:
            if httpx.get(url+"/ready",trust_env=False,timeout=1).status_code==200:break
        except httpx.HTTPError:pass
        time.sleep(.1)
    else:raise RuntimeError("local_workspace_not_ready")
    result={"url":url+"/","promotion_url":url+"/promotions","pid":child.pid,"app_version":APP_VERSION,"database":".runtime/promotion.sqlite3"}
    (runtime/"local-server.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps(result));return 0


if __name__=="__main__":raise SystemExit(main())
