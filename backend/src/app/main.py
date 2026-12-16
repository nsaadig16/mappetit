"""Punt d'entrada: crea l'app, registra middleware, routers, gestors d'errors i el scheduler."""
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.auth.router import router as auth_router
from app.auth.service import ensure_bootstrap_admin
from app.config import settings
from app.database import close_db, db, init_db
from app.errors import RegisterExceptionHandlers
from app.ingestion.base import mark_interrupted_runs
from app.ingestion.http_client import close_client
from app.logging import setup_logging
from app.middleware import request_id_middleware
from app.users.router import router as users_router

setup_logging()

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Crea els índexs i l'admin inicial i tanca els ETL interromputs en arrencar; tanca els clients en aturar."""
    await init_db()
    await ensure_bootstrap_admin(db)
    await mark_interrupted_runs(db)
    yield
    await close_client()
    await close_db()

app = FastAPI(title="mappetit API", version="0.1.0", lifespan=lifespan)
RegisterExceptionHandlers(app)
app.middleware("http")(request_id_middleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    expose_headers=["X-Request-ID"],
)
app.include_router(auth_router)
app.include_router(users_router)

@app.get("/health")
async def health() -> dict:
    """Estat del servei (provisional)."""
    # TODO (Naïm): estat de la BD i de cada font externa (últim èxit, últim error)
    return {"status": "ok"}
