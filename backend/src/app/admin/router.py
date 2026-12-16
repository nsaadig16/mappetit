"""GET /admin/raw/{table}, GET /admin/usage (requests per endpoint, per user, error rate)."""
from typing import Any

from fastapi import APIRouter, Depends, Query
from pymongo.asynchronous.database import AsyncDatabase

from app.admin import service
from app.admin.models import RETENTION_DAYS
from app.admin.schemas import RawTable, UsageReport
from app.auth.dependencies import require_admin
from app.database import get_db
from app.pagination import Page, PageParams

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


@router.get(
    "/usage",
    description=(
        "Usage of the API in the last `days`: total requests, requests per endpoint and per user (the 50 busiest "
        "of each), error rate (4xx + 5xx over the total) and average duration. Admin only."
    ),
)
async def usage(
    days: int = Query(7, ge=1, le=RETENTION_DAYS, description="Days to include, up to now"),
    db: AsyncDatabase = Depends(get_db),
) -> UsageReport:
    return await service.usage(db, days)


@router.get(
    "/raw/{table}",
    description=(
        "Stored documents of a collection filled by the ETLs (`countries`, `meals`, `area_country_map`, "
        "`etl_runs`), paginated. Any other collection gives 400. Admin only."
    ),
)
async def raw(
    table: RawTable,
    params: PageParams = Depends(),
    db: AsyncDatabase = Depends(get_db),
) -> Page[dict[str, Any]]:
    documents, total = await service.raw_documents(db, table, params)
    return Page[dict[str, Any]].build(documents, total, params)
