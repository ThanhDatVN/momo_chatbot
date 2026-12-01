"""Same-origin backend with the M3 review workflow; UI belongs to M4."""
import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app import APP_VERSION
from app.schemas import SCHEMA_VERSION
from app.api import router
from app.extraction.models import ExtractionError
from app.extraction.providers import configured_backend
from app.extraction.service import ExtractionService
from app.services.projects import ProjectService
from app.storage.sqlite import SQLiteStore
from app.runtime import SafeRequestLogMiddleware
from app.request_limits import RequestLimits, RequestQuota, RequestLimitMiddleware
from app.operations import recovery_hold_active
from app.sales.service import SalesService
from app.sales.api import router as sales_router
from app.sales.consultation import ConsultationService
from app.sales.consult_api import router as consult_router
from app.sales.quotes import QuoteService
from app.sales.quote_api import router as quote_router
from app.sales.care import CareService
from app.sales.care_api import router as care_router
from app.sales.desk import router as desk_router
from app.sales.shop_data import ShopDataService
from app.sales.shop_api import router as shop_router
from app.access_control import AccessService
from app.access_middleware import AccessMiddleware
from app.access_api import router as access_router
from app.sales.history_api import router as history_router
from app.revision_history import HistoryError
from app.sales.local_ai import configured_local_backend
from app.sales.remote_ai import configured_remote_backend
from app.sales.ai_service import SalesAIService
from app.sales.ai_api import router as ai_router
from fastapi.responses import JSONResponse

_DEFAULT_PROVIDER = object()


def create_app(*, store=None, provider=_DEFAULT_PROVIDER, sales_backend=_DEFAULT_PROVIDER, local_ai_backend=_DEFAULT_PROVIDER, request_limits=None, quota_clock=None):
    auto_local_ai = provider is _DEFAULT_PROVIDER
    store = store if store is not None else SQLiteStore(os.getenv("PROMOTION_DB", ".runtime/promotion.sqlite3"))
    recovery_held = recovery_hold_active(store)
    if recovery_held:
        # A real Sales provider may use a separate canonical ledger. Disable it
        # before provider configuration, so restoring a workspace cannot bypass the hold.
        provider = None
        sales_backend = None
        local_ai_backend = None
    if provider is _DEFAULT_PROVIDER:
        try:
            provider = ExtractionService(configured_backend(), store)
        except (ExtractionError, ValueError):
            provider = None
    app = FastAPI(title="Sales assistant workspace", version=APP_VERSION)
    app.state.recovery_reconciliation_required = recovery_held
    @app.exception_handler(HistoryError)
    async def history_error(request,exc):
        return JSONResponse({'detail':{'code':'history_integrity_failed','retryable':False}},status_code=503)
    app.state.request_limits = request_limits if request_limits is not None else RequestLimits.configured()
    app.state.request_quota = RequestQuota(store, **({'clock': quota_clock} if quota_clock is not None else {}))
    app.state.access = AccessService(store)
    app.add_middleware(AccessMiddleware, service=app.state.access)
    app.add_middleware(RequestLimitMiddleware, store=store, limits=app.state.request_limits, quota=app.state.request_quota)
    app.add_middleware(SafeRequestLogMiddleware)
    app.state.projects = ProjectService(store, provider)
    app.include_router(router(app.state.projects))
    app.state.sales = SalesService(store,getattr(provider,"backend",None) if sales_backend is _DEFAULT_PROVIDER else sales_backend)
    if local_ai_backend is _DEFAULT_PROVIDER:
        try:local_ai_backend=(configured_remote_backend() or configured_local_backend()) if auto_local_ai else None
        except ValueError:local_ai_backend=None
    app.state.sales_ai=SalesAIService(store,local_ai_backend)
    app.include_router(ai_router(app.state.sales_ai))
    app.include_router(access_router(app.state.access))
    app.include_router(history_router(store))
    app.state.shop_data = ShopDataService(store)
    app.include_router(shop_router(app.state.shop_data))
    app.include_router(sales_router(app.state.sales))
    app.state.consultations=ConsultationService(store,local_ai_backend or app.state.sales.assistant.backend)
    app.include_router(consult_router(app.state.consultations))
    app.include_router(desk_router(app.state.consultations))
    app.state.quotes=QuoteService(store)
    app.include_router(quote_router(app.state.quotes))
    app.state.care = CareService(store)
    app.include_router(care_router(app.state.care))
    static = Path(__file__).parent / "static"
    app.mount("/assets", StaticFiles(directory=static), name="assets")

    @app.get("/", include_in_schema=False)
    @app.get('/sales-data', include_in_schema=False)
    def workspace():
        return FileResponse(static / 'sales-data.html', headers={'Cache-Control': 'no-cache'})

    @app.get('/sales-legacy', include_in_schema=False)
    def legacy_workspace():
        return FileResponse(static / "sales.html", headers={"Cache-Control": "no-cache"})

    @app.get("/promotions",include_in_schema=False)
    def promotion_workspace():
        return FileResponse(static / "index.html", headers={"Cache-Control": "no-cache"})

    @app.get("/sales-import", include_in_schema=False)
    def sales_import():
        return FileResponse(static / "sales-import.html", headers={"Cache-Control":"no-cache"})

    @app.get('/sales-consult',include_in_schema=False)
    def sales_consult():
        return FileResponse(static/'sales-consult.html',headers={'Cache-Control':'no-cache'})

    @app.get('/sales-care', include_in_schema=False)
    def sales_care():
        return FileResponse(static/'sales-care.html', headers={'Cache-Control': 'no-cache'})

    @app.get('/sales-access', include_in_schema=False)
    def sales_access():
        return FileResponse(static/'sales-access.html', headers={'Cache-Control':'no-cache'})

    @app.get("/api/workspace")
    def capabilities():
        return {"provider_configured": provider is not None, "max_source_characters": 20_000,
                "recovery_reconciliation_required": recovery_held,
                "workspace_access_supported": True,
                "sales_ai_supported":True,"sales_ai_configured":local_ai_backend is not None,
                "sample_mode": "curated_synthetic_not_ai", "storage": "sqlite", "bundle_version": "promotion-bundle-0.1"}

    @app.get("/api/samples")
    def samples():
        from app.workspace_samples import get_sample
        return {"samples": [{k: v for k, v in get_sample(name).items() if k in {"id", "title", "text"}}
                            for name in ("fixed", "percentage", "missing")]}

    @app.post("/api/samples/{sample_id}/projects")
    def sample_project(sample_id: str):
        from fastapi import HTTPException
        try:
            return app.state.projects.create_sample(sample_id)
        except KeyError:
            raise HTTPException(404, detail={"code": "sample_not_found"}) from None

    @app.get("/health")
    def health():
        return {"status": "ok", "app_version": APP_VERSION, "schema_version": SCHEMA_VERSION}

    @app.get("/ready", include_in_schema=False)
    def ready():
        from fastapi import HTTPException
        try:
            with store.connect() as connection:
                connection.execute("SELECT 1 FROM projects LIMIT 1").fetchone()
        except Exception:
            raise HTTPException(503,detail={"code":"storage_unavailable"}) from None
        return {"status":"ready","storage":"sqlite","app_version":APP_VERSION}

    return app


app = create_app()
