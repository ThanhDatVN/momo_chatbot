"""M3 HTTP workflow. Project tokens and CAS are required; no public project listing."""
from typing import Annotated, Literal

from fastapi import APIRouter, Header, HTTPException
from pydantic import Field, StringConstraints, model_validator
from fastapi.responses import JSONResponse

from app.extraction.models import ExtractionError
from app.schemas import Description, FieldReview, PromotionSpec, StrictModel
from app.services.projects import ReviewError
from app.storage.sqlite import ConflictError
from app.verification.models import RunOptions
from app.scenarios import RequiredCase

Text = Annotated[str, StringConstraints(strict=True, min_length=1, max_length=20_000)]
Version = Annotated[int, Field(strict=True, ge=1)]
Actor = Annotated[str, StringConstraints(strict=True, min_length=1, max_length=200, pattern=r"\S")]


class NewProject(StrictModel):
    text: Text
    origin: Literal["synthetic", "public", "user_supplied"] = "user_supplied"
    url: Annotated[str, Field(max_length=2048)] | None = None


class VersionRequest(StrictModel):
    expected_version: Version


class SourceEdit(NewProject):
    expected_version: Version
    actor: Actor


class DraftEdit(VersionRequest):
    fields: Annotated[list[FieldReview], Field(min_length=1, max_length=64)]
    actor: Actor


class Approval(VersionRequest):
    reviewer: Actor
    limitations: Annotated[list[Description], Field(max_length=32)]
    acknowledged_unresolved: Annotated[list[Description], Field(max_length=64)] = Field(default_factory=list)


class RunRequest(VersionRequest):
    candidate: PromotionSpec | None = None
    candidate_id: str | None = None
    options: RunOptions = Field(default_factory=RunOptions)

    @model_validator(mode="after")
    def one_candidate(self):
        if (self.candidate is None) == (self.candidate_id is None):
            raise ValueError("provide candidate OR candidate_id")
        return self


class InitializeDraft(VersionRequest):
    mode: Literal["sample", "manual"]
    actor: Actor


class CandidateInput(VersionRequest):
    text: Text
    actor: Actor


class CandidateVersion(VersionRequest):
    spec: PromotionSpec
    actor: Actor


class RequiredCasesEdit(VersionRequest):
    cases: Annotated[list[RequiredCase],Field(max_length=32)]
    actor: Actor


class LocateQuote(StrictModel):
    quote: Text


def router(service):
    routes = APIRouter(prefix="/api/projects")

    def authorize(project_id, authorization):
        token = authorization[7:] if authorization and authorization.startswith("Bearer ") else ""
        if not token or not service.store.authorized(project_id, token):
            raise HTTPException(404, detail={"code": "project_not_found"})

    def failure(exc):
        if isinstance(exc, ConflictError):
            return HTTPException(409, detail={"code": str(exc)})
        if isinstance(exc, ReviewError):
            return HTTPException(422, detail={"code": exc.code, "paths": exc.paths})
        if isinstance(exc, ExtractionError):
            status = (429 if exc.code == "global_api_budget_exhausted" else 504 if exc.code == "provider_timeout" else
                      503 if exc.code.startswith(("provider_", "ollama_", "openai_")) else 422)
            return HTTPException(status, detail={"code": exc.code, "retryable": exc.retryable,
                                                 "calls": [c.model_dump(mode="json") for c in exc.calls]})
        return HTTPException(404, detail={"code": "not_found"})

    @routes.post("")
    def create(body: NewProject):
        return service.create(**body.model_dump())

    @routes.get("/{project_id}")
    def get(project_id: str, authorization: str | None = Header(default=None)):
        authorize(project_id, authorization)
        try:
            return service.view(project_id)
        except (ConflictError, KeyError) as exc:
            raise failure(exc) from None

    @routes.put("/{project_id}/source")
    def source(project_id: str, body: SourceEdit, authorization: str | None = Header(default=None)):
        authorize(project_id, authorization)
        try:
            return service.replace_source(project_id, **body.model_dump())
        except (ConflictError, KeyError) as exc:
            raise failure(exc) from None

    @routes.post("/{project_id}/extract")
    async def extract(project_id: str, body: VersionRequest, authorization: str | None = Header(default=None)):
        authorize(project_id, authorization)
        try:
            return await service.extract(project_id, **body.model_dump())
        except (ConflictError, KeyError, ExtractionError, ReviewError) as exc:
            raise failure(exc) from None

    @routes.post("/{project_id}/draft/initialize")
    def initialize(project_id: str, body: InitializeDraft, authorization: str | None = Header(default=None)):
        authorize(project_id, authorization)
        try:
            return service.initialize_draft(project_id, **body.model_dump())
        except (ConflictError, KeyError, ReviewError, ExtractionError) as exc:
            raise failure(exc) from None

    @routes.post("/{project_id}/evidence/locate")
    def locate(project_id: str, body: LocateQuote, authorization: str | None = Header(default=None)):
        authorize(project_id, authorization)
        project = service.load(project_id)
        source = project["sources"][-1]
        matches, offset = [], 0
        while len(matches) < 16:
            found = source["text"].find(body.quote, offset)
            if found < 0:
                break
            matches.append({"source_id": source["id"], "start": found, "end": found+len(body.quote), "quote": body.quote})
            offset = found+1
        if not matches:
            raise HTTPException(422, detail={"code": "quote_not_found"})
        return {"matches": matches, "source_hash": service.view(project_id)["source_hash"]}

    @routes.put("/{project_id}/candidate-draft")
    def candidate_draft(project_id: str, body: CandidateInput, authorization: str | None = Header(default=None)):
        authorize(project_id, authorization)
        try:
            return service.save_candidate_input(project_id, **body.model_dump())
        except (ConflictError, KeyError) as exc:
            raise failure(exc) from None

    @routes.put("/{project_id}/required-cases")
    def required_cases(project_id: str, body: RequiredCasesEdit, authorization: str | None = Header(default=None)):
        authorize(project_id,authorization)
        try:
            return service.save_required_cases(project_id,**body.model_dump(mode="json"))
        except (ConflictError,KeyError,ReviewError) as exc:
            raise failure(exc) from None

    @routes.post("/{project_id}/candidates")
    def candidate_version(project_id: str, body: CandidateVersion, authorization: str | None = Header(default=None)):
        authorize(project_id, authorization)
        try:
            return service.save_candidate(project_id, **body.model_dump(mode="json"))
        except (ConflictError, KeyError, ReviewError) as exc:
            raise failure(exc) from None

    @routes.put("/{project_id}/draft")
    def draft(project_id: str, body: DraftEdit, authorization: str | None = Header(default=None)):
        authorize(project_id, authorization)
        try:
            return service.edit(project_id, **body.model_dump())
        except (ConflictError, KeyError, ReviewError, ExtractionError) as exc:
            raise failure(exc) from None

    @routes.post("/{project_id}/approve")
    def approve(project_id: str, body: Approval, authorization: str | None = Header(default=None)):
        authorize(project_id, authorization)
        try:
            return service.approve(project_id, **body.model_dump())
        except (ConflictError, KeyError, ReviewError, ExtractionError) as exc:
            raise failure(exc) from None

    @routes.post("/{project_id}/runs")
    def run(project_id: str, body: RunRequest, authorization: str | None = Header(default=None)):
        authorize(project_id, authorization)
        try:
            return service.run(project_id, **body.model_dump(mode="json"))
        except (ConflictError, KeyError, ReviewError) as exc:
            raise failure(exc) from None

    @routes.get("/{project_id}/runs/{run_id}")
    def get_run(project_id: str, run_id: str, authorization: str | None = Header(default=None)):
        authorize(project_id, authorization)
        try:
            return service.get_run(project_id, run_id)
        except (ConflictError, KeyError) as exc:
            raise failure(exc) from None

    @routes.get("/{project_id}/runs/{run_id}/export")
    def export(project_id: str, run_id: str, authorization: str | None = Header(default=None)):
        authorize(project_id, authorization)
        try:
            return JSONResponse(service.export_run(project_id, run_id), headers={
                "Content-Disposition": 'attachment; filename="promotion-report.json"', "Cache-Control": "no-store"})
        except (ConflictError, KeyError, ReviewError) as exc:
            raise failure(exc) from None

    return routes
