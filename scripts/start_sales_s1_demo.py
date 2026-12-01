"""Start/reuse a SEPARATE S1 demo server. Never touches port 8000 or its DB."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time

import httpx

ROOT=Path(__file__).resolve().parents[1]


def main():
    runtime=ROOT/".runtime";runtime.mkdir(exist_ok=True)
    metadata=runtime/"sales-s1-server.json"
    with httpx.Client(trust_env=False,timeout=1) as client:
        if metadata.exists():
            previous=json.loads(metadata.read_text(encoding="utf-8"))
            # Read-only reuse check; never signal any existing process (including on Windows).
            try:
                if previous["origin"].startswith("http://127.0.0.1:") and previous["origin"] != "http://127.0.0.1:8000" and client.get(previous["url"]).status_code==200 and client.get(previous["origin"]+"/api/sales/imports/starter").status_code==200:
                    print(json.dumps(previous|{"reused":True}));return 0
            except (OSError,httpx.HTTPError):pass
        with socket.socket() as listener:
            listener.bind(("127.0.0.1",0));port=listener.getsockname()[1]
        origin=f"http://127.0.0.1:{port}"
        env=os.environ.copy();env.update(PROMOTION_DB=str(runtime/"sales-s1-demo.sqlite3"),PROMOTION_PROVIDER="ollama")
        env.pop("PROMOTION_OLLAMA_MODEL",None)
        with (runtime/"sales-s1.stdout.log").open("a",encoding="utf-8") as out,(runtime/"sales-s1.stderr.log").open("a",encoding="utf-8") as err:
            process=subprocess.Popen([sys.executable,"-m","uvicorn","app.main:app","--host","127.0.0.1","--port",str(port),"--no-access-log"],
                cwd=ROOT,env=env,stdout=out,stderr=err,creationflags=subprocess.CREATE_NO_WINDOW if os.name=="nt" else 0)
        try:
            end=time.monotonic()+15
            while time.monotonic()<end:
                if process.poll() is not None:raise RuntimeError("separate_demo_server_exited")
                try:
                    if client.get(origin+"/ready").status_code==200:break
                except httpx.HTTPError:pass
                time.sleep(.1)
            else:raise RuntimeError("separate_demo_server_not_ready")
        except Exception:
            process.terminate();process.wait(timeout=5);raise
    result={"url":origin+"/sales-import","origin":origin,"pid":process.pid,"database":".runtime/sales-s1-demo.sqlite3"}
    metadata.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result));return 0


if __name__=="__main__":raise SystemExit(main())
