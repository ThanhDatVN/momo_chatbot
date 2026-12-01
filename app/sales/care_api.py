from typing import Literal
from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import JSONResponse
from app.schemas import Token
from app.sales.care import CareError
from app.sales.care_models import CaseCreate, CaseAction, ManualEvent, GapCreate, GapAction, ManualTask, TaskAction
from app.storage.sqlite import AuthorizationError


def router(service):
    routes = APIRouter(tags=['Sales care S4'])
    base = '/api/sales/{wid}/care/{cid}'
    def token(value):
        return value[7:] if value and value.startswith('Bearer ') else ''
    def run(fn):
        try:
            return JSONResponse(fn(), headers={'Cache-Control': 'no-store'})
        except AuthorizationError:
            raise HTTPException(404, detail={'code': 'workspace_not_found'}) from None
        except CareError as exc:
            raise HTTPException(exc.status, detail={'code': exc.code}) from None

    @routes.get('/api/sales/imports/care-starter')
    def starter():
        from app.sales.care_demo import bundle
        return JSONResponse({'bundle': bundle()}, headers={'Cache-Control': 'no-store'})

    @routes.get(base)
    def context(wid: Token, cid: Token, order_id: Token | None = None,
                issue_kind: Literal['policy', 'order_status', 'returns', 'warranty', 'refund', 'human'] = 'returns', authorization: str | None = Header(default=None)):
        return run(lambda: service.context(wid, cid, token(authorization), order_id, issue_kind))

    @routes.post(base + '/cases')
    def create(wid: Token, cid: Token, body: CaseCreate, authorization: str | None = Header(default=None)):
        return run(lambda: service.create(wid, cid, token(authorization), body.model_dump(mode='json')))

    @routes.get(base + '/cases/{case_id}')
    def get(wid: Token, cid: Token, case_id: Token, authorization: str | None = Header(default=None)):
        return run(lambda: service.get(wid, cid, case_id, token(authorization)))

    @routes.post(base + '/cases/{case_id}/actions')
    def action(wid: Token, cid: Token, case_id: Token, body: CaseAction, authorization: str | None = Header(default=None)):
        return run(lambda: service.action(wid, cid, case_id, token(authorization), body.model_dump(mode='json')))

    @routes.post(base + '/orders/{order_id}/events')
    def event(wid: Token, cid: Token, order_id: Token, body: ManualEvent, authorization: str | None = Header(default=None)):
        return run(lambda: service.event(wid, cid, order_id, token(authorization), body.model_dump(mode='json')))

    @routes.post(base + '/cases/{case_id}/gaps')
    def gap(wid: Token, cid: Token, case_id: Token, body: GapCreate, authorization: str | None = Header(default=None)):
        return run(lambda: service.gap(wid, cid, case_id, token(authorization), body.model_dump(mode='json')))

    @routes.post(base + '/gaps/{gid}/actions')
    def review(wid: Token, cid: Token, gid: Token, body: GapAction, authorization: str | None = Header(default=None)):
        return run(lambda: service.gap_action(wid, cid, gid, token(authorization), body.model_dump(mode='json')))

    @routes.post(base + '/cases/{case_id}/tasks')
    def manual_task(wid: Token, cid: Token, case_id: Token, body: ManualTask, authorization: str | None = Header(default=None)):
        return run(lambda: service.manual_task(wid, cid, case_id, token(authorization), body.model_dump(mode='json')))

    @routes.post(base + '/tasks/{tid}/actions')
    def task_action(wid: Token, cid: Token, tid: Token, body: TaskAction, authorization: str | None = Header(default=None)):
        return run(lambda: service.task_action(wid, cid, tid, token(authorization), body.model_dump(mode='json')))
    return routes
