"""Fresh synthetic workflow and real AI preview on the isolated managed container."""
from hashlib import sha256
import json
from pathlib import Path
import secrets
import sys
import time
import urllib.request

FREE = "--free" in sys.argv
ORIGIN = "http://127.0.0.1:62302" if FREE else "http://127.0.0.1:62301"
ROOT = Path(__file__).resolve().parents[1]


def api(path, payload=None, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode()
    with urllib.request.urlopen(urllib.request.Request(ORIGIN + path, data=data, headers=headers), timeout=105) as response:
        return json.load(response)


def main():
    bundle = api("/api/sales/imports/starter")["bundle"]
    preview = api("/api/sales/imports/preview", {"bundle": bundle})
    assert preview["valid"]
    token = secrets.token_urlsafe(32)
    imported = api("/api/sales/imports/cloud_" + secrets.token_hex(8),
                   {"name": "Managed host workflow - synthetic", "bundle": bundle,
                    "preview_digest": preview["digest"]}, token)
    base = "/api/sales/" + imported["workspace_id"]
    consultation = api(base + "/consult", {"expected_version": 1, "customer_id": "customer_demo_1",
        "message_id": "cloud_message", "text": "Mình dùng thiết bị mẫu C, cần bộ sạc gọn bỏ túi, ngân sách tối đa 200k mỗi món.",
        "mode": "rules"}, token)
    before = api(base, token=token)
    started = time.monotonic()
    result = api(base + "/ai/assist/" + consultation["conversation"]["id"],
                 {"expected_version": consultation["version"], "idempotency_key": "cloud_real_ai"}, token)
    assert result["state"] == "complete", result.get("error", result["state"])
    run = result["run"]
    assert run["model_result"] and run["human_review_required"] and not run["sent"]
    assert run["call"]["charge_microusd"] == 0
    assert api(base, token=token) == before
    report = {"passed": True, "scope": "real AI preview on local managed Docker; not external host acceptance",
              "imported_synthetic_bundle": True, "consultation_created": True, "model_result": True,
              "human_review_required": True, "outbound_sent": False, "charge_microusd": 0,
              "business_workspace_unchanged_by_ai": True, "latency_s": round(time.monotonic() - started, 3),
              "before_sha256": sha256(json.dumps(before, ensure_ascii=False, sort_keys=True).encode()).hexdigest()}
    output = ROOT / (".runtime/cloud-check/free-workflow.json" if FREE else ".runtime/cloud-check/managed-workflow.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
