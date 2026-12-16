"""Esquemes de sortida de les execucions d'ETL."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.envelope import SourceQuality
from app.ingestion.models import EtlRun, EtlSource, EtlStatus, EtlTrigger


class EtlRunOut(BaseModel):
    """Una execució d'ETL tal com la veu l'admin."""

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
        """Construeix la sortida a partir del document d'`etl_runs`."""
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
    """Resposta 202 de `POST /etl/{source}/run`: l'execució continua en segon pla."""

    run_id: str
    source: EtlSource
    status: EtlStatus = "running"
    status_url: str


SourceState = Literal["ok", "stale", "failing", "no_data"]


class SourceStatus(BaseModel):
    """Estat d'una font externa per a `/health` i per al bloc `quality` de l'analítica."""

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
        """Versió reduïda per a `quality.sources` de l'embolcall analític."""
        return SourceQuality(
            last_success=self.last_success, age_hours=self.age_hours, last_error=self.last_error
        )
