"""Bounded HTTP ingress with SQLite counters shared by workers and restarts."""
import asyncio
from dataclasses import dataclass
import hashlib
import json
import math
import os
import re
import time

from starlette.concurrency import run_in_threadpool


@dataclass(frozen=True)
class RequestLimits:
    max_body_bytes: int = 2_000_000
    body_timeout_seconds: float = 15
    global_per_minute: int = 2000
    public_per_minute: int = 120
    workspace_per_minute: int = 600
    mutations_per_minute: int = 120
    creations_per_minute: int = 60
    creations_per_hour: int = 60
    global_creations_per_hour: int = 300

    def __post_init__(self):
        for field, value in self.__dict__.items():
            if field == 'body_timeout_seconds':
                if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value) or not 0 < value <= 120:
                    raise ValueError('invalid_request_limit')
            elif type(value) is not int or not 1 <= value <= 10_000_000:
                raise ValueError('invalid_request_limit')

    @classmethod
    def configured(cls):
        values = {}
        for field in cls.__dataclass_fields__:
            raw = os.getenv('SALES_HTTP_' + field.upper())
            if raw is not None:
                try:
                    values[field] = float(raw) if field == 'body_timeout_seconds' else int(raw)
                except ValueError:
                    raise ValueError('invalid_request_limit') from None
        return cls(**values)


class RequestQuota:
    def __init__(self, store, *, clock=time.time):
        self.store, self.clock = store, clock
        with store.connect() as db:
            db.execute('''CREATE TABLE IF NOT EXISTS http_quotas(
                key TEXT PRIMARY KEY, expires_at INTEGER NOT NULL, used INTEGER NOT NULL)''')

    def reserve(self, limits):
        """All buckets advance once or none do. No raw IP, token or record ID is stored."""
        stamp = self.clock(); buckets = []
        for name, identity, window, limit in limits:
            period = int(stamp // window)
            key = hashlib.sha256(f'{name}:{identity}:{window}:{period}'.encode()).hexdigest()
            buckets.append((key, (period + 1) * window, limit))
        with self.store.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('DELETE FROM http_quotas WHERE expires_at<=?', (stamp,))
            blocked = []
            for key, expires, limit in buckets:
                old = db.execute('SELECT used FROM http_quotas WHERE key=?', (key,)).fetchone()
                if old and old[0] >= limit:
                    blocked.append(max(1, math.ceil(expires - stamp)))
            if blocked:
                return max(blocked)
            for key, expires, _ in buckets:
                db.execute('INSERT INTO http_quotas VALUES(?,?,1) ON CONFLICT(key) DO UPDATE SET used=used+1',
                           (key, expires))
        return 0


CREATIONS = re.compile(r'^/api/(?:sales(?:/shops/[^/]+|/imports/(?!preview(?:/|$))[^/]+)?|projects|samples/[^/]+/projects)/?$')
WORKSPACE = re.compile(r'^/api/(?:sales|projects)/([A-Za-z0-9_-]{1,64})(?:/|$)')
WRITES = {'POST', 'PUT', 'PATCH', 'DELETE'}


class RequestLimitMiddleware:
    def __init__(self, app, *, store, limits, quota):
        self.app, self.store, self.limits, self.quota = app, store, limits, quota

    async def reply(self, send, status, code, *, retry_after=None):
        headers = [(b'content-type', b'application/json')]
        if retry_after is not None:
            headers.append((b'retry-after', str(retry_after).encode()))
        await send({'type': 'http.response.start', 'status': status, 'headers': headers})
        await send({'type': 'http.response.body', 'body': json.dumps({'detail': {
            'code': code, 'retryable': status in {408, 429, 503}}}).encode()})

    async def __call__(self, scope, receive, send):
        path = scope.get('path', '')
        if scope['type'] != 'http' or not path.startswith('/api/'):
            return await self.app(scope, receive, send)
        method = scope.get('method', '')
        headers = {k.lower(): v for k, v in scope.get('headers', [])}
        limit = self.limits
        length = headers.get(b'content-length')
        if length is not None:
            try:
                declared = int(length)
                if declared < 0: raise ValueError
            except ValueError:
                return await self.reply(send, 400, 'invalid_content_length')
            if declared > limit.max_body_bytes:
                return await self.reply(send, 413, 'request_body_too_large')
        creation = method == 'POST' and bool(CREATIONS.fullmatch(path))
        # ASGI peer is supplied by the server. Never parse forwarded headers here.
        peer = (scope.get('client') or ('unknown',))[0]
        buckets = [('global', 'server', 60, limit.global_per_minute)]
        match = WORKSPACE.match(path)
        authorization = headers.get(b'authorization', b'').decode('latin-1')
        secret = authorization[7:] if authorization.startswith('Bearer ') else ''
        wid = match[1] if match and match[1] not in {'imports', 'shops'} else None
        authorized = bool(wid and secret and len(secret) <= 200 and
                          await run_in_threadpool(self.store.authorized, wid, secret))
        if authorized:
            buckets.append(('workspace', wid, 60, limit.workspace_per_minute))
            if method in WRITES:
                buckets.append(('mutations', wid, 60, limit.mutations_per_minute))
        else:
            buckets.append(('public', peer, 60, limit.public_per_minute))
        if creation:
            buckets += [('create_minute', peer, 60, limit.creations_per_minute),
                        ('create_hour', peer, 3600, limit.creations_per_hour),
                        ('create_global', 'server', 3600, limit.global_creations_per_hour)]
        retry = await run_in_threadpool(self.quota.reserve, buckets)
        if retry:
            return await self.reply(send, 429, 'request_rate_limited', retry_after=retry)
        # Buffer before routing, so a late oversized chunk can never follow a business write.
        body = bytearray()
        try:
            async with asyncio.timeout(limit.body_timeout_seconds):
                while True:
                    message = await receive()
                    if message['type'] == 'http.disconnect':
                        return
                    chunk = message.get('body', b'')
                    if len(body) + len(chunk) > limit.max_body_bytes:
                        return await self.reply(send, 413, 'request_body_too_large')
                    body.extend(chunk)
                    if not message.get('more_body', False):
                        break
        except TimeoutError:
            return await self.reply(send, 408, 'request_body_timeout')
        delivered = False
        async def buffered_receive():
            nonlocal delivered
            if not delivered:
                delivered = True
                return {'type': 'http.request', 'body': bytes(body), 'more_body': False}
            return await receive()
        return await self.app(scope, buffered_receive, send)
