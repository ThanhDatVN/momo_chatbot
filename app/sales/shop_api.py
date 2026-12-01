from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import JSONResponse
from app.schemas import Token
from app.sales.shop_models import NewShop, DataPreview, DataCommit, DataReview
from app.sales.shop_data import DataError
from app.storage.sqlite import AuthorizationError, ConflictError


def router(service):
    routes = APIRouter(prefix='/api/sales', tags=['Shop data'])

    def token(header):
        return header[7:] if header and header.startswith('Bearer ') else ''

    def auth(wid, header):
        secret = token(header)
        if not secret or not service.store.authorized(wid, secret):
            raise HTTPException(404, detail={'code': 'workspace_not_found'})
        return secret

    def run(fn):
        try: return JSONResponse(fn(), headers={'Cache-Control': 'no-store'})
        except DataError as exc:
            raise HTTPException(exc.status, detail={'code': exc.code, 'errors': exc.errors}) from None
        except AuthorizationError:
            raise HTTPException(404, detail={'code': 'workspace_not_found'}) from None
        except ConflictError as exc:
            raise HTTPException(409, detail={'code': str(exc)}) from None

    @routes.post('/shops/{creation_key}')
    def create(creation_key: Token, body: NewShop, authorization: str | None = Header(default=None)):
        secret = token(authorization)
        if not 32 <= len(secret) <= 200:
            raise HTTPException(422, detail={'code': 'new_shop_requires_bearer_secret_min_32'})
        return run(lambda: service.create(creation_key, secret, body))

    @routes.get('/{wid}/data')
    def view(wid: Token, authorization: str | None = Header(default=None)):
        auth(wid, authorization)
        return run(lambda: service.view(wid))

    @routes.post('/{wid}/data/preview')
    def preview(wid: Token, body: DataPreview, authorization: str | None = Header(default=None)):
        auth(wid, authorization)
        return run(lambda: service.preview(wid, body))

    @routes.post('/{wid}/data/commit')
    def commit(wid: Token, body: DataCommit, authorization: str | None = Header(default=None)):
        secret = auth(wid, authorization)
        return run(lambda: service.commit(wid, secret, body))

    @routes.post('/{wid}/data/review')
    def review(wid: Token, body: DataReview, authorization: str | None = Header(default=None)):
        secret = auth(wid, authorization)
        return run(lambda: service.review(wid, secret, body))

    return routes
