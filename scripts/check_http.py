"""Actual localhost HTTP smoke; temporary DB, provider disabled, no paid calls."""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]


def http_smoke():
    with tempfile.TemporaryDirectory() as temp:
        with socket.socket() as socket_handle:
            socket_handle.bind(("127.0.0.1", 0))
            port = socket_handle.getsockname()[1]
        environment = os.environ.copy()
        environment.update(PROMOTION_DB=str(Path(temp)/"smoke.sqlite3"), PROMOTION_PROVIDER="ollama")
        environment.pop("PROMOTION_OLLAMA_MODEL", None)
        process = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
            cwd=ROOT, env=environment, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        started = time.perf_counter_ns()
        try:
            with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=2, trust_env=False) as client:
                deadline = time.monotonic()+15
                while True:
                    try:
                        health = client.get("/health")
                        health.raise_for_status()
                        break
                    except httpx.HTTPError:
                        if process.poll() is not None or time.monotonic() >= deadline:
                            raise RuntimeError("localhost_server_unavailable") from None
                        time.sleep(.1)
                created = client.post("/api/projects", json={"text": "Synthetic localhost smoke fixture.", "origin": "synthetic"})
                created.raise_for_status()
                project = created.json()
                path = "/api/projects/"+project["id"]
                headers = {"Authorization": "Bearer "+project["project_token"]}
                unauthorized = client.get(path)
                failed_extract = client.post(path+"/extract", headers=headers, json={"expected_version": project["version"]})
                restored = client.get(path, headers=headers)
                restored.raise_for_status()
                preserved = restored.json()["draft"] is None and restored.json()["version"] == project["version"]
                passed = health.status_code == 200 and unauthorized.status_code == 404 and failed_extract.status_code == 503 and preserved
                return {"passed": passed, "kind": "actual_localhost_http_smoke_provider_disabled", "model_calls": 0,
                        "health_status": health.status_code, "create_status": created.status_code,
                        "unauthorized_status": unauthorized.status_code, "unconfigured_provider_status": failed_extract.status_code,
                        "draft_preserved": preserved, "measured_latency_ms": (time.perf_counter_ns()-started)//1_000_000}
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


if __name__ == "__main__":
    result = http_smoke()
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["passed"] else 1)
