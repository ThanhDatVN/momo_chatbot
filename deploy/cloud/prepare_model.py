"""Download and verify the exact demo model before starting the public app."""
import json
import time
import urllib.request

ORIGIN = "http://127.0.0.1:11434"
MODEL = "qwen3:4b"
DIGEST = "359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7"


def request(path, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    return urllib.request.urlopen(urllib.request.Request(
        ORIGIN + path, data=data, headers={"Content-Type": "application/json"}), timeout=600)


def main():
    with request("/api/tags") as response:
        models = json.load(response)["models"]
    model = next((item for item in models if item["name"] == MODEL), None)
    # Reuse a verified model without touching its mutable remote tag on restart.
    if model is None:
        last_status = None
        with request("/api/pull", {"model": MODEL, "stream": True}) as response:
            for line in response:
                event = json.loads(line)
                if event.get("error"):
                    raise RuntimeError(event["error"])
                status = event.get("status")
                if status != last_status:
                    print(status, flush=True)
                    last_status = status
        with request("/api/tags") as response:
            models = json.load(response)["models"]
        model = next((item for item in models if item["name"] == MODEL), None)
    if model is None or model.get("digest") != DIGEST:
        raise RuntimeError("model_digest_mismatch: refuse to start app")
    with request("/api/show", {"model": MODEL}) as response:
        metadata = json.load(response)
    if metadata.get("remote_host") or metadata.get("remote_model") or metadata.get("details", {}).get("format") != "gguf":
        raise RuntimeError("model_is_not_local_gguf")
    print(json.dumps({"model": MODEL, "digest": DIGEST, "verified_at": int(time.time())}), flush=True)


if __name__ == "__main__":
    main()
