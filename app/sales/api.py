from typing import Annotated,Literal
from fastapi import APIRouter,Header,HTTPException
from fastapi.responses import JSONResponse
from pydantic import Field
from app.schemas import StrictModel,Token
from app.sales.models import Name,Text,ProductInput,CustomerInput,AssistInput,OrderInput,FollowupInput
from app.services.projects import ReviewError
from app.storage.sqlite import ConflictError
from app.extraction.models import ExtractionError
from app.sales import importer
from app.sales.data_adapter import starter_bundle, workflow_view
from app.sales.workflow import VERSION


class NewWorkspace(StrictModel):
    name: Name
    demo: bool = False


class Versioned(StrictModel):
    expected_version: Annotated[int,Field(strict=True,ge=1)]


class ProductEdit(Versioned):
    product: ProductInput


class CustomerEdit(Versioned):
    customer: CustomerInput


class Policies(StrictModel):
    shipping: Text = ""
    returns: Text = ""
    warranty: Text = ""


class PolicyEdit(Versioned):
    policies: Policies


class FollowupStatus(Versioned):
    status: Literal["pending","done"]


class ReplyEdit(Versioned):
    reply: Annotated[str,Field(strict=True,min_length=1,max_length=4000,pattern=r"\S")]


class ImportPreview(StrictModel):
    bundle: dict


class ImportCommit(ImportPreview):
    name: Name
    preview_digest: Annotated[str,Field(pattern=r"^[a-f0-9]{64}$")]


def router(service):
    routes=APIRouter(prefix="/api/sales",tags=["Sales assistant"])
    def auth(wid,authorization):
        token=authorization[7:] if authorization and authorization.startswith("Bearer ") else ""
        if not token or not service.store.authorized(wid,token):raise HTTPException(404,detail={"code":"workspace_not_found"})
    def run(fn):
        try:return fn()
        except ConflictError as exc:raise HTTPException(409,detail={"code":str(exc)}) from None
        except KeyError:raise HTTPException(404,detail={"code":"record_not_found"}) from None
        except ReviewError as exc:raise HTTPException(422,detail={"code":exc.code}) from None
    @routes.post("")
    def create(body:NewWorkspace):return service.create(**body.model_dump())
    @routes.get("/imports/starter")
    def starter():
        return JSONResponse({"bundle":starter_bundle()},headers={"Cache-Control":"no-store"})
    @routes.get('/imports/scenarios')
    def scenarios():
        from app.sales.scenario_data import catalog
        return JSONResponse({'scenarios':catalog()},headers={'Cache-Control':'no-store'})
    @routes.get('/imports/scenarios/{scenario_id}')
    def scenario(scenario_id:Token):
        from app.sales.scenario_data import scenario_bundle
        return JSONResponse(run(lambda:scenario_bundle(scenario_id)),headers={'Cache-Control':'no-store'})
    @routes.post("/imports/preview")
    def import_preview(body:ImportPreview):
        result=importer.preview(body.bundle)
        return JSONResponse(result,status_code=200 if result["valid"] else 422,headers={"Cache-Control":"no-store"})
    @routes.post("/imports/{import_key}")
    def import_commit(import_key:Token,body:ImportCommit,authorization:str|None=Header(default=None)):
        token=authorization[7:] if authorization and authorization.startswith("Bearer ") else ""
        if len(token)<32 or len(token)>200:
            raise HTTPException(422,detail={"code":"import_requires_new_bearer_secret_min_32"})
        result=run(lambda:importer.commit(service.store,body.bundle,name=body.name,import_key=import_key,
                                        token=token,preview_digest=body.preview_digest))
        return JSONResponse(result,status_code=200 if result["valid"] else 422,headers={"Cache-Control":"no-store"})
    @routes.get("/{wid}/workflow")
    def workflow(wid:Token,authorization:str|None=Header(default=None)):
        auth(wid,authorization)
        return run(lambda:{"workflow":workflow_view(service.load(wid)),
                           "read_only_adapter": "workflow" not in service.load(wid)})
    @routes.post("/{wid}/workflow/migrate")
    def migrate(wid:Token,body:Versioned,authorization:str|None=Header(default=None)):
        auth(wid,authorization)
        return run(lambda:importer.migrate(service.store,service.load(wid),expected_version=body.expected_version))
    @routes.get("/{wid}")
    def get(wid:Token,authorization:str|None=Header(default=None)):
        auth(wid,authorization);return run(lambda:service.view(wid))
    @routes.post("/{wid}/products")
    def product(wid:Token,body:ProductEdit,authorization:str|None=Header(default=None)):
        auth(wid,authorization);return run(lambda:service.product(wid,**body.model_dump(mode="json")))
    @routes.put("/{wid}/products/{product_id}")
    def product_edit(wid:Token,product_id:Token,body:ProductEdit,authorization:str|None=Header(default=None)):
        auth(wid,authorization);return run(lambda:service.product(wid,product_id=product_id,**body.model_dump(mode="json")))
    @routes.put("/{wid}/policies")
    def policies(wid:Token,body:PolicyEdit,authorization:str|None=Header(default=None)):
        auth(wid,authorization);return run(lambda:service.policies(wid,**body.model_dump(mode="json")))
    @routes.post("/{wid}/customers")
    def customer(wid:Token,body:CustomerEdit,authorization:str|None=Header(default=None)):
        auth(wid,authorization);return run(lambda:service.customer(wid,**body.model_dump(mode="json")))
    @routes.put("/{wid}/customers/{customer_id}")
    def customer_edit(wid:Token,customer_id:Token,body:CustomerEdit,authorization:str|None=Header(default=None)):
        auth(wid,authorization);return run(lambda:service.customer(wid,customer_id=customer_id,**body.model_dump(mode="json")))
    @routes.post("/{wid}/assist")
    async def assist(wid:Token,body:AssistInput,authorization:str|None=Header(default=None)):
        auth(wid,authorization)
        try:return await service.assist(wid,body.model_dump(mode="json"))
        except ExtractionError as exc:
            status=429 if exc.code=="global_api_budget_exhausted" else 504 if exc.code=="provider_timeout" else 503 if exc.code.startswith(("provider_","ollama_","openai_")) else 422
            raise HTTPException(status,detail={"code":exc.code,"retryable":exc.retryable}) from None
        except (ConflictError,KeyError,ReviewError) as exc:
            def fail():raise exc
            return run(fail)
    @routes.post("/{wid}/orders")
    def order(wid:Token,body:OrderInput,authorization:str|None=Header(default=None)):
        auth(wid,authorization);return run(lambda:service.order(wid,body.model_dump(mode="json")))
    @routes.put("/{wid}/drafts/{draft_id}")
    def reply(wid:Token,draft_id:Token,body:ReplyEdit,authorization:str|None=Header(default=None)):
        auth(wid,authorization);return run(lambda:service.edit_reply(wid,draft_id=draft_id,**body.model_dump(mode="json")))
    @routes.post("/{wid}/followups")
    def followup(wid:Token,body:FollowupInput,authorization:str|None=Header(default=None)):
        auth(wid,authorization);return run(lambda:service.followup(wid,body.model_dump(mode="json")))
    @routes.put("/{wid}/followups/{followup_id}")
    def followup_status(wid:Token,followup_id:Token,body:FollowupStatus,authorization:str|None=Header(default=None)):
        auth(wid,authorization);return run(lambda:service.finish_followup(wid,followup_id=followup_id,**body.model_dump(mode="json")))
    @routes.get("/{wid}/export")
    def export(wid:Token,authorization:str|None=Header(default=None)):
        auth(wid,authorization)
        return run(lambda:JSONResponse({"format":VERSION if "workflow" in service.load(wid) else "sales-workspace-0.1","workspace":service.view(wid),
            "note":"Private customer data; drafts only. No messages sent, stock reserved or payments processed."},
            headers={"Cache-Control":"no-store","Content-Disposition":'attachment; filename="sales-workspace.json"'}))
    return routes
