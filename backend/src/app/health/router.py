"""GET /health: BD + cada font externa (last_success, last_error, edat de les dades)."""
from fastapi import APIRouter, Depends, Response, status
from pymongo.asynchronous.database import AsyncDatabase

from app.database import get_db
from app.health.service import HealthReport, build_report

router = APIRouter(tags=["health"])


@router.get(
    "/health",
    description=(
        "Public. Status of the database and of each external source: `ok`, `stale` (data older than "
        "2x its cron interval), `failing` (last run failed) or `no_data`; with the last successful run, "
        "the age of the data in hours and the last error. Overall `degraded` if any source is not `ok`; "
        "503 and `down` if the database does not answer."
    ),
)
async def health(response: Response, db: AsyncDatabase = Depends(get_db)) -> HealthReport:
    """Estat de la BD i de les fonts externes."""
    report = await build_report(db)
    if report.status == "down":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return report
