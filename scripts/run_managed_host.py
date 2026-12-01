"""Supervise local Ollama and FastAPI together on a single persistent host."""
import os
import signal
import subprocess
import sys
import time
import urllib.request
from pathlib import Path


def storage():
    state = Path("/state")
    if not state.is_mount():
        raise RuntimeError("persistent_volume_required_at_/state")
    for name in ("db", "models", "home"):
        folder = state / name
        folder.mkdir(mode=0o700, exist_ok=True)
        if os.geteuid() == 0:
            os.chown(folder, 10001, 10001)
    if os.geteuid() == 0:
        os.setgroups([])
        os.setgid(10001)
        os.setuid(10001)
    # Fail before serving if the real database directory cannot be written.
    probe = state / "db" / ".write-probe"
    probe.write_text("ok", encoding="ascii")
    probe.unlink()


def main():
    storage()
    port = int(os.getenv("PORT", "8000"))
    if not 1024 <= port <= 65535:
        raise ValueError("invalid_http_port")
    children = []

    def stop(signum, _frame):
        raise SystemExit(128 + signum)

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    try:
        engine = subprocess.Popen(["ollama", "serve"])
        children.append(engine)
        deadline = time.monotonic() + 45
        while True:
            if engine.poll() is not None:
                raise RuntimeError("ollama_exited_during_startup")
            try:
                with urllib.request.urlopen("http://127.0.0.1:11434/api/version", timeout=2) as response:
                    if response.status == 200:
                        break
            except OSError:
                pass
            if time.monotonic() >= deadline:
                raise RuntimeError("ollama_startup_timeout")
            time.sleep(0.25)
        import prepare_model
        prepare_model.main()
        web = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0",
                                "--port", str(port), "--workers", "1", "--no-access-log", "--no-proxy-headers",
                                "--timeout-keep-alive", "5", "--limit-concurrency", "32"])
        children.append(web)
        print("Momo ready to serve; model pinned; persistent storage mounted", flush=True)
        while True:
            if any(child.poll() is not None for child in children):
                raise RuntimeError("managed_child_exited")
            time.sleep(0.5)
    finally:
        for child in reversed(children):
            if child.poll() is None:
                child.terminate()
        deadline = time.monotonic() + 50
        for child in reversed(children):
            try:
                child.wait(timeout=max(0.1, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


if __name__ == "__main__":
    main()
