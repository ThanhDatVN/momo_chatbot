from fastapi import APIRouter,Header,HTTPException
from fastapi.responses import JSONResponse
from app.schemas import Token
from app.sales.quote_models import QuoteCreate,Revalidate,Confirm,ContextEdit,DemoEvent,QuoteRevision,CompareQuotes
from app.sales.quotes import QuoteError
from app.storage.sqlite import AuthorizationError


def router(service):
    routes=APIRouter(tags=['Sales quotes 0.2'])
    base='/api/sales/{wid}/consult/{cid}/quotes'
    def token(authorization):return authorization[7:] if authorization and authorization.startswith('Bearer ') else ''
    def run(fn):
        try:
            data=fn();status=data.pop('http_status',200)
            return JSONResponse(data,status_code=status,headers={'Cache-Control':'no-store'})
        except AuthorizationError:raise HTTPException(404,detail={'code':'workspace_not_found'}) from None
        except QuoteError as exc:raise HTTPException(exc.status,detail={'code':exc.code}) from None
    @routes.get('/api/sales/imports/quote-starter')
    def starter():
        from app.sales.quote_demo import bundle
        return {'bundle':bundle()}
    @routes.post(base)
    def create(wid:Token,cid:Token,body:QuoteCreate,authorization:str|None=Header(default=None)):
        return run(lambda:service.create(wid,cid,token(authorization),body.model_dump(mode='json',exclude_unset=True)))
    @routes.post('/api/sales/{wid}/consult/{cid}/compare-quotes')
    def compare(wid:Token,cid:Token,body:CompareQuotes,authorization:str|None=Header(default=None)):
        return run(lambda:service.compare(wid,cid,token(authorization),body.model_dump(mode='json')))
    @routes.get(base+'/{qid}')
    def get(wid:Token,cid:Token,qid:Token,authorization:str|None=Header(default=None)):
        return run(lambda:service.get(wid,cid,qid,token(authorization)))
    @routes.post(base+'/{qid}/revalidate')
    def revalidate(wid:Token,cid:Token,qid:Token,body:Revalidate,authorization:str|None=Header(default=None)):
        return run(lambda:service.revalidate(wid,cid,qid,token(authorization),body.model_dump(mode='json')))
    @routes.post(base+'/{qid}/confirm')
    def confirm(wid:Token,cid:Token,qid:Token,body:Confirm,authorization:str|None=Header(default=None)):
        return run(lambda:service.confirm(wid,cid,qid,token(authorization),body.model_dump(mode='json')))
    @routes.post(base+'/{qid}/context')
    def context(wid:Token,cid:Token,qid:Token,body:ContextEdit,authorization:str|None=Header(default=None)):
        return run(lambda:service.edit_context(wid,cid,qid,token(authorization),body.model_dump(mode='json',exclude_unset=True)))
    @routes.post(base+'/{qid}/demo-event')
    def demo_event(wid:Token,cid:Token,qid:Token,body:DemoEvent,authorization:str|None=Header(default=None)):
        return run(lambda:service.demo_event(wid,cid,qid,token(authorization),body.model_dump(mode='json')))
    @routes.post(base+'/{qid}/revise')
    def revise(wid:Token,cid:Token,qid:Token,body:QuoteRevision,authorization:str|None=Header(default=None)):
        return run(lambda:service.revise(wid,cid,qid,token(authorization),body.model_dump(mode='json',exclude_unset=True)))
    return routes
