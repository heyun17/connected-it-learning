from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from server.db.database import SessionLocal
from server.db.init_db import create_schema, seed_demo_data
from server.routes.api import router as api_router
from server.routes.pages import router as pages_router

BASE_DIR = Path(__file__).resolve().parent


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_schema()
    with SessionLocal() as db:
        seed_demo_data(db)
    yield


api = FastAPI(
    title="Connected IT Learning API",
    version="0.2.0",
    lifespan=lifespan,
)

api.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
api.include_router(api_router)
api.include_router(pages_router)


@api.get("/health")
def health():
    return {"status": "ok"}
