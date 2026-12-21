"""Output schemas of the ETL runs."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.envelope import SourceQuality
from app.ingestion.models import EtlRun, EtlSource, EtlStatus, EtlTrigger


class EtlRunOut(BaseModel):
    """An ETL run as the admin sees it."""

    run_id: str
    source: EtlSource
    trigger: EtlTrigger
    status: EtlStatus
    started_at: datetime
    finished_at: datetime | None
    duration_seconds: float | None
    fetched: int
    stored: int
    skipped: int
    error: str | None

    @classmethod
    def from_run(cls, run: EtlRun) -> "EtlRunOut":
        """Builds the output from the `etl_runs` document."""
        duration = (
            round((run.finished_at - run.started_at).total_seconds(), 2) if run.finished_at else None
        )
        return cls(
            run_id=str(run.id),
            source=run.source,
            trigger=run.trigger,
            status=run.status,
            started_at=run.started_at,
            finished_at=run.finished_at,
            duration_seconds=duration,
            fetched=run.fetched,
            stored=run.stored,
            skipped=run.skipped,
            error=run.error,
        )


class EtlRunAccepted(BaseModel):
    """202 response of `POST /etl/{source}/run`: the run continues in the background."""

    run_id: str
    source: EtlSource
    status: EtlStatus = "running"
    status_url: str


SourceState = Literal["ok", "stale", "failing", "no_data"]


class SourceStatus(BaseModel):
    """State of an external source for `/health` and for the `quality` block of the analytics."""

    status: SourceState
    degraded: bool
    running: bool
    last_success: datetime | None
    age_hours: float | None
    last_run_status: EtlStatus | None
    last_error: str | None
    last_error_at: datetime | None
    next_run: datetime | None

    def to_quality(self) -> SourceQuality:
        """Reduced version for `quality.sources` of the analytics envelope."""
        return SourceQuality(
            last_success=self.last_success, age_hours=self.age_hours, last_error=self.last_error
        )
