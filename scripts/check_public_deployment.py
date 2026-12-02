"""Create a fresh fictional judge workspace and verify a deployed Railway app."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import secrets
import time
import httpx

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / ".runtime/cloud-check"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True)
    parser.add_argument("--create-synthetic", action="store_true")
    args = parser.parse_args()
    origin = args.url.rstrip("/")
    if not re.fullmatch(r"https://[a-z0-9-]+\.up\.railway\.app", origin):
        raise ValueError("explicit_railway_https_origin_required")
    client = httpx.Client(timeout=110, trust_env=False)

    def api(path, payload=None, token=None):
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = "Bearer " + token
        response = client.request("GET" if payload is None else "POST", origin + path, json=payload, headers=headers)
        response.raise_for_status()
        return response.json()

    report = {"origin": origin, "https_ready": api("/ready")["status"] == "ready"}
    for path in ("/sales-data", "/sales-consult", "/sales-care", "/sales-access", "/sales-import"):
        response = client.get(origin + path)
        assert response.status_code == 200 and b"<!DOCTYPE" in response.content.upper()
    report["five_public_pages"] = True
    status = api("/api/sales-ai/status")
    assert status["ready"] and status["provider"] == "huggingface_zero_gpu" and not status["local_only"]
    report["real_remote_model_ready"] = True
    if not args.create_synthetic:
        print(json.dumps(report))
        return
    if (RUN / "judge-workspace.json").exists():
        raise RuntimeError("judge_workspace_already_prepared_use_existing_private_receipt")
    bundle = api("/api/sales/imports/starter")["bundle"]
    preview = api("/api/sales/imports/preview", {"bundle": bundle})
    assert preview["valid"]
    token = secrets.token_urlsafe(32)
    imported = api("/api/sales/imports/judges_" + secrets.token_hex(8),
        {"name": "Minh An - Cua hang dung thu BGK", "bundle": bundle, "preview_digest": preview["digest"]}, token)
    base = "/api/sales/" + imported["workspace_id"]
    consultation = api(base + "/consult", {"expected_version": 1, "customer_id": "customer_demo_1",
        "message_id": "judge_first_message", "text": "Mình dùng thiết bị mẫu C, cần bộ sạc gọn bỏ túi, tối đa 200k mỗi món.",
        "mode": "rules"}, token)
    before = api(base, token=token)
    RUN.mkdir(parents=True, exist_ok=True)
    # This one synthetic capability is intended for the judge guide; all others stay private.
    private = {"origin": origin, "workspace_id": imported["workspace_id"], "token": token,
        "conversation_id": consultation["conversation"]["id"], "version": consultation["version"],
        "name": "Minh An - Cua hang dung thu BGK", "synthetic_only": True,
        "expected_sha256": sha256(json.dumps(before, ensure_ascii=False, sort_keys=True).encode()).hexdigest()}
    (RUN / "judge-workspace.json").write_text(json.dumps(private, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    try:
        api(base)
        raise AssertionError("workspace_was_public_without_capability")
    except httpx.HTTPStatusError as error:
        assert error.response.status_code == 404
    started = time.monotonic()
    result = api(base + "/ai/assist/" + private["conversation_id"],
                 {"expected_version": consultation["version"], "idempotency_key": "judge_real_preview"}, token)
    assert result["state"] == "complete", result.get("error", result["state"])
    run = result["run"]
    assert run["model_result"] and run["human_review_required"] and not run["sent"]
    assert run["provider"] == "huggingface_zero_gpu" and run["call"]["charge_microusd"] == 0
    assert api(base, token=token) == before
    report.update({"passed": True, "fresh_synthetic_judge_workspace": True, "capability_required": True,
                   "fresh_real_ai_preview": True, "outbound_sent": False, "charge_microusd": 0,
                   "ai_did_not_mutate_business_data": True, "latency_s": round(time.monotonic() - started, 3),
                   "external_restart_verified": False, "external_redeploy_verified": False,
                   "external_restore_verified": False})
    (RUN / "public-checks.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
