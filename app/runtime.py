"""Operational HTTP logs contain route templates only, never request data or errors."""
import json
import logging
import time
import uuid

LOGGER = logging.getLogger("promotion.requests")
if not LOGGER.handlers:
    LOGGER.addHandler(logging.StreamHandler())
LOGGER.setLevel(logging.INFO)
LOGGER.propagate = False


class SafeRequestLogMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        started = time.perf_counter_ns(); request_id = uuid.uuid4().hex
        status = 500; response_started = False

        async def safe_send(message):
            nonlocal status, response_started
            if message["type"] == "http.response.start":
                status = message["status"]; response_started = True
                headers = list(message.get("headers",[]))
                headers += [(b"x-request-id",request_id.encode()),(b"referrer-policy",b"no-referrer"),
                            (b"x-content-type-options",b"nosniff")]
                if scope.get("path", "").startswith("/api/"):
                    headers = [(k,v) for k,v in headers if k.lower() != b"cache-control"]+[(b"cache-control",b"no-store")]
                message = message | {"headers":headers}
            await send(message)

        try:
            await self.app(scope,receive,safe_send)
        except Exception:
            # Never format provider exceptions/tracebacks, which may contain keys or source text.
            if not response_started:
                await safe_send({"type":"http.response.start","status":500,"headers":[(b"content-type",b"application/json")]})
                await safe_send({"type":"http.response.body","body":b'{"detail":{"code":"internal_error","retryable":false}}'})
            else:
                await send({"type":"http.response.body","body":b""})
        finally:
            route = scope.get("route")
            template = getattr(route,"path", "unmatched")
            method = scope.get("method")
            LOGGER.info(json.dumps({"event":"http_request","request_id":request_id,
                "method":method if method in {"GET","POST","PUT","DELETE","HEAD","OPTIONS","PATCH"} else "OTHER",
                "route":template,"status":status,"latency_ms":round((time.perf_counter_ns()-started)/1_000_000,3)},ensure_ascii=True))
