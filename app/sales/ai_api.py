from fastapi import APIRouter,Header,HTTPException
from fastapi.responses import JSONResponse
from app.schemas import Token
from app.sales.ai_models import AssistRequest
from app.sales.ai_context import AIError


def router(service):
    routes=APIRouter(tags=['Local Sales AI'])
    def secret(header):return header[7:] if header and header.startswith('Bearer ') else ''
    def result(value):return JSONResponse(value,status_code=202 if value.get('state')=='running' else 200,headers={'Cache-Control':'no-store'})
    async def run(operation):
        try:return result(await operation())
        except AIError as exc:raise HTTPException(exc.status,detail={'code':exc.code}) from None
    @routes.get('/api/sales-ai/status')
    async def status():return await run(service.status)
    @routes.get('/api/sales/{wid}/ai/assist/{cid}')
    async def get(wid:Token,cid:Token,authorization:str|None=Header(default=None)):
        async def operation():return service.get(wid,cid,secret(authorization))
        return await run(operation)
    @routes.post('/api/sales/{wid}/ai/assist/{cid}')
    async def generate(wid:Token,cid:Token,body:AssistRequest,authorization:str|None=Header(default=None)):
        return await run(lambda:service.generate(wid,cid,secret(authorization),body))
    @routes.get('/api/sales/{wid}/ai/requests/{key}')
    async def request(wid:Token,key:Token,authorization:str|None=Header(default=None)):
        async def operation():return service.request(wid,key,secret(authorization))
        return await run(operation)
    return routes
