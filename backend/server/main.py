from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from starlette.middleware.sessions import SessionMiddleware

from server.core.config import SESSION_SECRET
from server.db.database import SessionLocal
from server.db.init_db import create_schema
from server.db.loader import normalize_legacy_scope_values
from server.monitoring import PrometheusMiddleware, metrics_response
from server.routes.api import router as api_router
from server.routes.design_v4 import router as design_router
from server.routes.pages import router as pages_router

BASE_DIR = Path(__file__).resolve().parent


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    create_schema()
    with SessionLocal() as db:
        normalize_legacy_scope_values(db)
    yield


api = FastAPI(
    title="Connected IT Learning API",
    version="0.7.1",
    lifespan=lifespan,
)

# max_age=None makes this a browser-session cookie.
# Closing the browser ends the selected-user session.
api.add_middleware(PrometheusMiddleware)
api.add_middleware(
    SessionMiddleware,
    secret_key=SESSION_SECRET,
    session_cookie="connected_it_session",
    max_age=None,
    same_site="lax",
    https_only=False,
)

api.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
api.include_router(api_router)
api.include_router(pages_router)
api.include_router(design_router)


@api.get("/metrics", include_in_schema=False)
def metrics() -> Response:
    return metrics_response()


@api.get("/health", response_model=None)
def health() -> dict[str, str] | JSONResponse:
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return JSONResponse(
            status_code=503,
            content={
                "status": "degraded",
                "database": "unavailable",
                "version": "0.7.1",
            },
        )

    return {"status": "ok", "database": "ok", "version": "0.7.1"}
