"""Punt d'entrada: crea l'app, registra middleware, routers, gestors d'errors i el scheduler."""
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database import close_db, get_db, init_db
from app.ingestion.base import mark_interrupted_runs
from app.ingestion.http_client import close_client


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Crea els índexs i tanca les execucions d'ETL interrompudes en arrencar; tanca els clients en aturar."""
    await init_db()
    await mark_interrupted_runs(get_db())
    yield
    await close_client()
    await close_db()


app = FastAPI(title="mappetit API", version="0.1.0", lifespan=lifespan)


@app.get("/health")
async def health() -> dict:
    """Estat del servei (provisional)."""
    # TODO (Naïm): estat de la BD i de cada font externa (últim èxit, últim error)
    return {"status": "ok"}
