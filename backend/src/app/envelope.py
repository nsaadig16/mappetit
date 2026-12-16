"""Envelope for analytics responses: data, meta, quality (freshness, degraded, incomplete)."""
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


# Freshness of an external source: last successful ETL, age of the data and last error.
class SourceQuality(BaseModel):
    last_success: datetime | None = None
    age_hours: float | None = None
    last_error: str | None = None


# Data quality: whether it is degraded, the state of each source and what is missing.
class Quality(BaseModel):
    degraded: bool = False
    sources: dict[str, SourceQuality] = Field(default_factory=dict)
    missing: list[str] = Field(default_factory=list)


# Response of all the /analytics/* endpoints: `{data, meta, quality}`.
class Envelope[T](BaseModel):
    data: T
    # Pagination or applied parameters; empty if the endpoint has none
    meta: dict[str, Any] = Field(default_factory=dict)
    quality: Quality
