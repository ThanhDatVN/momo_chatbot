from typing import Annotated, Literal
from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import JSONResponse
from pydantic import Field
from app.schemas import StrictModel, Token, Timestamp
from app.sales.models import Name
from app.access_control import AccessError

Digest = Annotated[str, Field(pattern=r'^[a-f0-9]{64}$')]


class EnableAccess(StrictModel):
    expected_workspace_version: Annotated[int, Field(strict=True, ge=1)]
    owner_name: Name
    credential_hash: Digest
    idempotency_key: Token
    acknowledged_legacy_key_disabled: Literal[True]


class AccessMutation(StrictModel):
    expected_access_version: Annotated[int, Field(strict=True, ge=1)]
    idempotency_key: Token


class GrantAccess(AccessMutation):
    name: Name
    role: Literal['manager', 'reviewer', 'seller', 'viewer']
    credential_hash: Digest
    expires_at: Timestamp


class RevokeAccess(AccessMutation):
    credential_id: Token


class RotateAccess(RevokeAccess):
    credential_hash: Digest


def router(service):
    routes = APIRouter(prefix='/api/sales/{wid}/access', tags=['Workspace access'])
    def secret(header): return header[7:] if header and header.startswith('Bearer ') else ''
    def run(operation):
        try: return JSONResponse(operation(), headers={'Cache-Control':'no-store'})
        except AccessError as exc: raise HTTPException(exc.status, detail={'code':exc.code}) from None

    @routes.get('/me')
    def me(wid: Token, authorization: str | None = Header(default=None)):
        return run(lambda: service.me(wid, secret(authorization)))

    @routes.get('')
    def view(wid: Token, authorization: str | None = Header(default=None)):
        return run(lambda: service.view(wid, secret(authorization)))

    @routes.post('/enable')
    def enable(wid: Token, body: EnableAccess, authorization: str | None = Header(default=None)):
        return run(lambda: service.enable(wid, secret(authorization), body))

    @routes.post('/grants')
    def grant(wid: Token, body: GrantAccess, authorization: str | None = Header(default=None)):
        return run(lambda: service.grant(wid, secret(authorization), body))

    @routes.post('/revoke')
    def revoke(wid: Token, body: RevokeAccess, authorization: str | None = Header(default=None)):
        return run(lambda: service.revoke(wid, secret(authorization), body))

    @routes.post('/rotate')
    def rotate(wid: Token, body: RotateAccess, authorization: str | None = Header(default=None)):
        return run(lambda: service.rotate(wid, secret(authorization), body))

    return routes
