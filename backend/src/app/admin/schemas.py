"""Responses of /admin/usage and tables allowed in /admin/raw."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

# Closed list: users, refresh_tokens and request_log are never exposed as raw data
RawTable = Literal["countries", "meals", "area_country_map", "etl_runs"]


class UsageCounts(BaseModel):
    requests: int = 0
    client_errors: int = Field(0, description="Responses with a 4xx status")
    server_errors: int = Field(0, description="Responses with a 5xx status")
    error_rate: float | None = Field(None, description="(4xx + 5xx) / requests; null without requests")
    avg_duration_ms: float | None = None


class EndpointUsage(UsageCounts):
    method: str
    path: str


class UserUsage(UsageCounts):
    user_id: str | None = Field(description="null = requests without a valid token (login, health...)")
    username: str | None


class UsageReport(BaseModel):
    since: datetime
    summary: UsageCounts
    by_endpoint: list[EndpointUsage]
    by_user: list[UserUsage]
