"""Low-memory web process for a free host with a persistent SQLite volume."""
import os
from pathlib import Path
import sys


def main():
    state = Path("/state")
    if not state.is_mount():
        raise RuntimeError("persistent_volume_required_at_/state")
    database_dir = state / "db"
    database_dir.mkdir(mode=0o700, exist_ok=True)
    if os.geteuid() == 0:
        os.chown(database_dir, 10001, 10001)
        os.setgroups([])
        os.setgid(10001)
        os.setuid(10001)
    port = int(os.getenv("PORT", "8000"))
    if not 1024 <= port <= 65535:
        raise ValueError("invalid_http_port")
    os.execv(sys.executable, [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0",
                             "--port", str(port), "--workers", "1", "--no-access-log", "--no-proxy-headers",
                             "--timeout-keep-alive", "5", "--limit-concurrency", "16"])


if __name__ == "__main__":
    main()
