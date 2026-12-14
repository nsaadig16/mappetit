"""Punt d'entrada: crea l'app, registra middleware, routers, gestors d'errors i el scheduler."""
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.auth.router import router as auth_router
from app.auth.service import ensure_bootstrap_admin
from app.database import close_db, db, init_db
from app.errors import RegisterExceptionHandlers
from app.logging import setup_logging
from app.middleware import request_id_middleware

setup_logging()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Crea els índexs i l'admin inicial en arrencar; tanca el client de MongoDB en aturar."""
    await init_db()
    await ensure_bootstrap_admin(db)
    yield
    await close_db()


app = FastAPI(title="mappetit API", version="0.1.0", lifespan=lifespan)
RegisterExceptionHandlers(app)
app.middleware("http")(request_id_middleware)
app.include_router(auth_router)


@app.get("/health")
async def health() -> dict:
    """Estat del servei (provisional)."""
    # TODO (Naïm): estat de la BD i de cada font externa (últim èxit, últim error)
    return {"status": "ok"}
