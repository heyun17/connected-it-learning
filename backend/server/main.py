from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from server.core.config import SESSION_SECRET
from server.db.database import SessionLocal
from server.db.init_db import create_schema
from server.db.loader import load_seed_data, normalize_legacy_scope_values
from server.routes.api import router as api_router
from server.routes.pages import router as pages_router

BASE_DIR = Path(__file__).resolve().parent


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    create_schema()
    with SessionLocal() as db:
        normalize_legacy_scope_values(db)
        load_seed_data(db)
    yield


api = FastAPI(
    title="Connected IT Learning API",
    version="0.7.1",
    lifespan=lifespan,
)

# max_age=None makes this a browser-session cookie.
# Closing the browser ends the selected-user session.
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


@api.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "version": "0.7.1"}
