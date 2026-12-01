"""HTTP permission gate and server-bound actor fields for managed Sales workspaces."""
import json
import re
from starlette.concurrency import run_in_threadpool
from app.access_control import AccessError, PERMISSIONS, REQUEST_ACCESS, permission

SCOPED = re.compile(r'^/api/sales/([A-Za-z0-9_-]{1,64})(/.*)?$')


class AccessMiddleware:
    def __init__(self, app, *, service):
        self.app, self.service = app, service

    async def __call__(self, scope, receive, send):
        match = SCOPED.fullmatch(scope.get('path','')) if scope['type']=='http' else None
        if not match or match[1] in {'imports','shops'}:
            return await self.app(scope, receive, send)
        wid, suffix = match[1], (match[2] or '').rstrip('/')
        # Enable has its own root-only atomic authentication and receipt-only replay.
        if suffix == '/access/enable':
            return await self.app(scope, receive, send)
        headers = {k.lower():v for k,v in scope.get('headers',[])}
        header = headers.get(b'authorization',b'').decode('latin-1')
        secret = header[7:] if header.startswith('Bearer ') else ''
        actor = await run_in_threadpool(self.service.resolve, wid, secret)
        required = permission(scope.get('method',''), suffix)
        if actor is None or required not in PERMISSIONS[actor['role']]:
            status = 404 if actor is None else 403
            code = 'workspace_not_found' if actor is None else 'permission_denied'
            await send({'type':'http.response.start','status':status,'headers':[(b'content-type',b'application/json')]})
            return await send({'type':'http.response.body','body':json.dumps({'detail':{'code':code}}).encode()})
        context = {'wid':wid,'secret':secret,'actor':actor,'permission':required}
        context_token = REQUEST_ACCESS.set(context)
        try:
            if actor['managed'] and scope.get('method') in {'POST','PUT','PATCH'} and (suffix == '/data/review' or suffix.startswith('/care/')):
                message = await receive()
                raw = message.get('body',b'')
                try: body = json.loads(raw)
                except (ValueError,UnicodeDecodeError): body = None
                if isinstance(body,dict):
                    body['reviewer' if suffix == '/data/review' else 'actor'] = actor['name']
                    raw = json.dumps(body,ensure_ascii=False).encode()
                supplied = False
                async def actor_receive():
                    nonlocal supplied
                    if not supplied:
                        supplied = True
                        return {'type':'http.request','body':raw,'more_body':False}
                    return await receive()
                return await self.app(scope,actor_receive,send)
            return await self.app(scope,receive,send)
        except AccessError as exc:
            await send({'type':'http.response.start','status':exc.status,'headers':[(b'content-type',b'application/json')]})
            return await send({'type':'http.response.body','body':json.dumps({'detail':{'code':exc.code}}).encode()})
        finally:
            REQUEST_ACCESS.reset(context_token)
