from fastapi import APIRouter,Header,HTTPException
from app.sales.consult_models import StartConversation,Turn,Analyze,Correction
from app.schemas import Token
from app.services.projects import ReviewError
from app.storage.sqlite import ConflictError


def router(service):
    routes=APIRouter(prefix='/api/sales/{wid}/consult',tags=['Sales consultation 0.2'])
    def auth(wid,authorization):
        token=authorization[7:] if authorization and authorization.startswith('Bearer ') else ''
        if not token or not service.store.authorized(wid,token):raise HTTPException(404,detail={'code':'workspace_not_found'})
    async def run(operation):
        try:return await operation()
        except KeyError:raise HTTPException(404,detail={'code':'record_not_found'}) from None
        except ConflictError as exc:raise HTTPException(409,detail={'code':str(exc)}) from None
        except ReviewError as exc:raise HTTPException(422,detail={'code':exc.code}) from None
    @routes.get('')
    async def index(wid:Token,authorization:str|None=Header(default=None)):
        auth(wid,authorization)
        async def op():return service.index(wid)
        return await run(op)
    @routes.get('/{cid}')
    async def get(wid:Token,cid:Token,authorization:str|None=Header(default=None)):
        auth(wid,authorization)
        async def op():return service.view(wid,cid)
        return await run(op)
    @routes.post('')
    async def create(wid:Token,body:StartConversation,authorization:str|None=Header(default=None)):
        auth(wid,authorization);request=body.model_dump(mode='json');customer=request.pop('customer_id')
        return await run(lambda:service.turn(wid,None,request,customer_id=customer))
    @routes.post('/{cid}/messages')
    async def message(wid:Token,cid:Token,body:Turn,authorization:str|None=Header(default=None)):
        auth(wid,authorization)
        return await run(lambda:service.turn(wid,cid,body.model_dump(mode='json')))
    @routes.post('/{cid}/analyze')
    async def analyze(wid:Token,cid:Token,body:Analyze,authorization:str|None=Header(default=None)):
        auth(wid,authorization)
        return await run(lambda:service.process(wid,cid,**body.model_dump(mode='json')))
    @routes.post('/{cid}/corrections')
    async def correct(wid:Token,cid:Token,body:Correction,authorization:str|None=Header(default=None)):
        auth(wid,authorization)
        return await run(lambda:service.turn(wid,cid,body.model_dump(mode='json'),correction=True))
    return routes
