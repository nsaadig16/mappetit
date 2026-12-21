"""MongoDB connection (replica set): async client, DB access and index creation."""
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
    # Writes acknowledged by the majority of the replica set and reads that cannot be
    # rolled back by a primary election
    w="majority",
    readConcernLevel="majority",
    retryWrites=True,
)

db: AsyncDatabase = client[settings.mongodb_db]


def get_db() -> AsyncDatabase:
    """FastAPI dependency: returns the DB (the client already manages the connection pool)."""
    return db


def _collect_indexes() -> dict[str, list[IndexModel]]:
    """Collects the indexes declared in all the model modules (`INDEXES` variable)."""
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
    """Creates the indexes of all the collections (idempotent; replaces the migrations)."""
    for collection, models in _collect_indexes().items():
        await db[collection].create_indexes(models)


async def check_database(timeout: float = 2.0) -> bool:
    """Returns True if the replica set responds within the time limit (for GET /health)."""
    try:
        async with asyncio.timeout(timeout):
            await client.admin.command("ping")
        return True
    except (PyMongoError, OSError, TimeoutError):
        return False


async def close_db() -> None:
    """Closes the client when the application stops."""
    await client.close()
