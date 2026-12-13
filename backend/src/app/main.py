"""Punt d'entrada: crea l'app, registra middleware, routers, gestors d'errors i el scheduler."""
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.auth.router import router as auth_router
from app.database import close_db, init_db
from app.errors import RegisterExceptionHandlers


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Crea els índexs de MongoDB en arrencar i tanca el client en aturar."""
    await init_db()
    yield
    await close_db()


app = FastAPI(title="mappetit API", version="0.1.0", lifespan=lifespan)
RegisterExceptionHandlers(app)
app.include_router(auth_router)


@app.get("/health")
async def health() -> dict:
    """Estat del servei (provisional)."""
    # TODO (Naïm): estat de la BD i de cada font externa (últim èxit, últim error)
    return {"status": "ok"}
