"""Exercise only the isolated Docker smoke deployment; no existing demo DB."""
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANAGED = "--managed" in sys.argv
FREE = "--free" in sys.argv
ORIGIN = "http://127.0.0.1:62302" if FREE else "http://127.0.0.1:62301" if MANAGED else "http://127.0.0.1:62300"
COMPOSE = (["docker", "compose", "-f", "deploy/free.smoke.yaml"] if FREE else
           ["docker", "compose", "-f", "deploy/managed.smoke.yaml"] if MANAGED else
           ["docker", "compose", "-f", "deploy/cloud.compose.yaml", "-f", "deploy/cloud.smoke.yaml"])


def api(path, payload=None, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    data = None if payload is None else json.dumps(payload).encode()
    with urllib.request.urlopen(urllib.request.Request(ORIGIN + path, data=data, headers=headers), timeout=100) as response:
        return json.load(response)


def ready():
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        try:
            assert api("/ready")["status"] == "ready"
            return
        except (OSError, ValueError, AssertionError):
            time.sleep(1)
    raise RuntimeError("container_readiness_timeout")


def compose(*args):
    subprocess.run(COMPOSE + list(args), cwd=ROOT, check=True, timeout=180, capture_output=True)


def main():
    ready()
    checks = {"fresh_container_ready": True}
    for path in ("/sales-data", "/sales-consult", "/sales-care", "/sales-access", "/sales-import"):
        with urllib.request.urlopen(ORIGIN + path) as response:
            assert response.status == 200 and b"<!DOCTYPE" in response.read().upper()
    checks["five_product_pages"] = True
    status = api("/api/sales-ai/status")
    assert status["ready"] and status["model"] == "qwen3:4b", status
    checks["pinned_model_ready"] = True
    workspace = api("/api/sales", {"name": "Cloud durability smoke - synthetic", "demo": True})
    token, wid = workspace["workspace_token"], workspace["id"]
    try:
        api("/api/sales/" + wid)
        raise AssertionError("workspace_access_was_public")
    except urllib.error.HTTPError as error:
        assert error.code == 404
    checks["workspace_requires_capability"] = True
    original = api("/api/sales/" + wid, token=token)
    compose("restart", "app")
    ready()
    assert api("/api/sales/" + wid, token=token) == original
    checks["restart_preserves_workspace_and_access"] = True
    compose("up", "-d", "--no-deps", "--force-recreate", "app")
    ready()
    assert api("/api/sales/" + wid, token=token) == original
    checks["recreate_preserves_workspace_and_access"] = True
    inference_code = '''import asyncio,json
from app.sales.local_ai import configured_local_backend
from app.sales.remote_ai import configured_remote_backend
async def run():
 b=configured_remote_backend() or configured_local_backend()
 r=await b.complete([{'role':'user','content':'Viết một lời chào ngắn bằng tiếng Việt cho cửa hàng. Trả JSON với khóa reply.'}],max_output_tokens=64,timeout_s=90,schema={'type':'object','properties':{'reply':{'type':'string'}},'required':['reply'],'additionalProperties':False})
 value=json.loads(r.text)
 assert value.get('reply') and r.output_tokens>0 and r.status=='complete'
 print(json.dumps({'real_model':True,'output_tokens':r.output_tokens,'generation_ms':r.generation_ms,'prompt_ms':r.prompt_ms,'load_ms':r.load_ms}))
asyncio.run(run())'''
    result = subprocess.run(COMPOSE + ["exec", "-T", "app", "python", "-c", inference_code],
                            cwd=ROOT, check=True, capture_output=True, text=True, timeout=110)
    checks["real_container_model_completion"] = json.loads(result.stdout)
    report = {"passed": True, "scope": "local Docker only; external HTTPS and cloud host remain unverified", "checks": checks}
    target = ROOT / (".runtime/cloud-check/free-receipt.json" if FREE else ".runtime/cloud-check/managed-receipt.json" if MANAGED else ".runtime/cloud-check/receipt.json")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
