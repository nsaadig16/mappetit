"""Entry point: creates the app, registers middleware, routers, error handlers and the scheduler."""
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.admin.router import router as admin_router
from app.admin.service import flush_requests
from app.analytics import cache as analytics_cache
from app.analytics.router import router as analytics_router
from app.auth.router import router as auth_router
from app.auth.service import ensure_bootstrap_admin
from app.config import settings
from app.database import close_db, db, init_db
from app.errors import RegisterExceptionHandlers
from app.health.router import router as health_router
from app.ingestion.base import mark_interrupted_runs
from app.ingestion.http_client import close_client
from app.ingestion.mapping import rebuild_area_map
from app.ingestion.router import router as etl_router
from app.ingestion.scheduler import start_scheduler, stop_scheduler
from app.logging import setup_logging
from app.middleware import request_id_middleware, usage_middleware
from app.recipes.router import router as recipes_router
from app.users.router import router as users_router

setup_logging()

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """On startup: indexes, initial admin, interrupted ETLs, area mapping, cache and scheduler; on shutdown: scheduler and clients."""
    await init_db()
    await ensure_bootstrap_admin(db)
    await mark_interrupted_runs(db)
    # With the data already there: a change in the mapping applies without waiting for any ETL
    await rebuild_area_map(db, datetime.now(UTC))
    await analytics_cache.invalidate()  # The data or the code may have changed while the API was stopped
    await start_scheduler(db)
    yield
    stop_scheduler()
    await close_client()
    await analytics_cache.close()
    await flush_requests()
    await close_db()

app = FastAPI(title="mappetit API", version="0.1.0", lifespan=lifespan)
RegisterExceptionHandlers(app)
# The last one added is the outermost: request_id also covers the logs of usage_middleware
app.middleware("http")(usage_middleware)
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
app.include_router(etl_router)
app.include_router(analytics_router)
app.include_router(recipes_router)
app.include_router(admin_router)
app.include_router(health_router)
