"""Embolcall de respostes analítiques: data, meta, quality (freshness, degraded, incomplete)."""
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class SourceQuality(BaseModel):
    """Frescor d'una font externa: últim ETL correcte, edat de les dades i últim error."""

    last_success: datetime | None = None
    age_hours: float | None = None
    last_error: str | None = None


class Quality(BaseModel):
    """Qualitat de les dades: si estan degradades, l'estat de cada font i què falta."""

    degraded: bool = False
    sources: dict[str, SourceQuality] = Field(default_factory=dict)
    missing: list[str] = Field(default_factory=list)


class Envelope[T](BaseModel):
    """Resposta de tots els endpoints /analytics/*: `{data, meta, quality}`."""

    data: T
    # Paginació o paràmetres aplicats; buit si l'endpoint no en té
    meta: dict[str, Any] = Field(default_factory=dict)
    quality: Quality
