"""Disposable actual HTTP test server, with a persistent DB for its context lifetime."""
from contextlib import contextmanager
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time

import httpx

ROOT = Path(__file__).resolve().parents[1]


def acceptance_limits():
    """Explicit high limits for disposable regression traffic, never used by demo launchers."""
    return {'SALES_HTTP_'+name.upper(): 100_000 for name in (
        'global_per_minute', 'public_per_minute', 'workspace_per_minute', 'mutations_per_minute',
        'creations_per_minute', 'creations_per_hour', 'global_creations_per_hour')}


@contextmanager
def local_server(database=None, *, http_limits=None, test_app=None, ai_model=None, ai_digest=None):
    with tempfile.TemporaryDirectory() as temp:
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        environment = os.environ.copy()
        environment.update(PROMOTION_DB=str(database or Path(temp)/"workspace.sqlite3"), PROMOTION_PROVIDER="ollama")
        environment.update({key: str(value) for key, value in (acceptance_limits() if http_limits is None else http_limits).items()})
        environment.pop("PROMOTION_OLLAMA_MODEL", None)
        environment.pop("PROMOTION_SALES_AI_MODEL",None)
        environment.pop("PROMOTION_SALES_AI_DIGEST",None)
        if ai_model:
            if test_app:raise ValueError('real_model_and_test_app_cannot_be_combined')
            environment['PROMOTION_SALES_AI_MODEL']=ai_model
            environment['PROMOTION_SALES_AI_DIGEST']=ai_digest or ''
        if test_app not in {None, 'limits_server:app','ai_server:app'}:
            raise ValueError('unsupported_test_app')
        command=[sys.executable, "-m", "uvicorn", test_app or "app.main:app", "--host", "127.0.0.1", "--port", str(port), "--no-proxy-headers"]
        if test_app:command+=['--app-dir','tests']
        process = subprocess.Popen(command,
            cwd=ROOT, env=environment, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        url = f"http://127.0.0.1:{port}"
        try:
            deadline = time.monotonic()+15
            with httpx.Client(timeout=1, trust_env=False) as client:
                while True:
                    try:
                        response = client.get(url+"/health")
                        response.raise_for_status()
                        break
                    except httpx.HTTPError:
                        if time.monotonic() >= deadline or process.poll() is not None:
                            raise RuntimeError("test_server_unavailable") from None
                        time.sleep(.1)
            yield url
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
