"""Connexió a MongoDB (replica set): client async, accés a la BD i creació d'índexs."""
import asyncio

from pymongo import AsyncMongoClient, IndexModel
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import PyMongoError

from app.config import settings

client: AsyncMongoClient = AsyncMongoClient(
    settings.mongodb_url,
    tz_aware=True,
    maxPoolSize=20,
    serverSelectionTimeoutMS=5_000,
    # Escriptures confirmades per la majoria del replica set i lectures que no poden ser
    # desfetes per una elecció de primari
    w="majority",
    readConcernLevel="majority",
    retryWrites=True,
)

db: AsyncDatabase = client[settings.mongodb_db]


def get_db() -> AsyncDatabase:
    """Dependència de FastAPI: retorna la BD (el client ja gestiona el pool de connexions)."""
    return db


def _collect_indexes() -> dict[str, list[IndexModel]]:
    """Recull els índexs declarats a tots els mòduls de models (variable `INDEXES`)."""
    from app.admin import models as admin_models
    from app.auth import models as auth_models
    from app.ingestion import models as ingestion_models
    from app.users import models as users_models

    indexes: dict[str, list[IndexModel]] = {}
    for module in (ingestion_models, users_models, auth_models, admin_models):
        for collection, models in module.INDEXES.items():
            indexes.setdefault(collection, []).extend(models)
    return indexes


async def init_db() -> None:
    """Crea els índexs de totes les col·leccions (idempotent; substitueix les migracions)."""
    for collection, models in _collect_indexes().items():
        await db[collection].create_indexes(models)


async def check_database(timeout: float = 2.0) -> bool:
    """Retorna True si el replica set respon dins del temps límit (per a GET /health)."""
    try:
        async with asyncio.timeout(timeout):
            await client.admin.command("ping")
        return True
    except (PyMongoError, OSError, TimeoutError):
        return False


async def close_db() -> None:
    """Tanca el client en aturar l'aplicació."""
    await client.close()
