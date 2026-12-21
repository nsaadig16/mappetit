"""POST /etl/{source}/run (202 + run_id), GET /etl/{source}/results, GET /etl/{source}/history."""
from fastapi import APIRouter, Depends, Query, status
from pymongo.asynchronous.database import AsyncDatabase

from app.auth.dependencies import require_admin
from app.database import get_db
from app.ingestion import service
from app.ingestion.models import EtlSource, EtlStatus
from app.ingestion.schemas import EtlRunAccepted, EtlRunOut
from app.pagination import Page, PageParams

router = APIRouter(prefix="/etl", tags=["etl"], dependencies=[Depends(require_admin)])


@router.post(
    "/{source}/run",
    status_code=status.HTTP_202_ACCEPTED,
    description=(
        "Starts a manual run of the ETL of a source (`mealdb` or `countries`) in the background and "
        "returns its `run_id` at once. 409 if that source already has a run in progress. Admin only."
    ),
)
async def run_etl(source: EtlSource, db: AsyncDatabase = Depends(get_db)) -> EtlRunAccepted:
    """Launches a manual run of a source's ETL."""
    run_id = await service.start_run(db, source)
    return EtlRunAccepted(run_id=run_id, source=source, status_url=f"/etl/{source}/runs/{run_id}")


@router.get(
    "/{source}/results",
    description=(
        "Last run of a source (it can still be `running`): counters `fetched` (records downloaded), "
        "`stored` (new or changed documents), `skipped` (invalid records) and `error`. "
        "404 if it has never run. Admin only."
    ),
)
async def last_result(source: EtlSource, db: AsyncDatabase = Depends(get_db)) -> EtlRunOut:
    """Result of the last run of a source."""
    return EtlRunOut.from_run(await service.get_latest_run(db, source))


@router.get(
    "/{source}/history",
    description="Paginated log of all the runs of a source, newest first; can be filtered by `status`. Admin only.",
)
async def history(
    source: EtlSource,
    run_status: EtlStatus | None = Query(None, alias="status", description="Only runs with this status"),
    params: PageParams = Depends(),
    db: AsyncDatabase = Depends(get_db),
) -> Page[EtlRunOut]:
    """Paginated history of the runs of a source."""
    runs, total = await service.list_runs(db, source, params, run_status)
    return Page[EtlRunOut].build([EtlRunOut.from_run(r) for r in runs], total, params)


@router.get(
    "/{source}/runs/{run_id}",
    description="One run by its `run_id` (the one returned by `POST /etl/{source}/run`), to follow it. Admin only.",
)
async def get_run(source: EtlSource, run_id: str, db: AsyncDatabase = Depends(get_db)) -> EtlRunOut:
    """State of a specific run."""
    return EtlRunOut.from_run(await service.get_run(db, source, run_id))
