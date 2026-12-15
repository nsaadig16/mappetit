"""Validated page/limit parameters and reusable Page[T] schema."""
import math
from dataclasses import dataclass

from fastapi import Query
from pydantic import BaseModel

MAX_LIMIT = 100


# ?page=&limit= parameters (default 1/20, max. 100); an out-of-range value gives a 400.
@dataclass
class PageParams:
    page: int = Query(1, ge=1, description="Page number (starts at 1)")
    limit: int = Query(20, ge=1, le=MAX_LIMIT, description="Items per page (max. 100)")

    # How many documents MongoDB has to skip (`.skip()`).
    @property
    def skip(self) -> int:
        return (self.page - 1) * self.limit


# Pagination metadata: page, size, total items and total pages.
class PageMeta(BaseModel):
    page: int
    limit: int
    total: int
    pages: int


# Paginated list `{data, meta}` (/users, /etl/*/history...).
class Page[T](BaseModel):
    data: list[T]
    meta: PageMeta

    # Builds the response; an out-of-range page returns empty data (200), not an error.
    @classmethod
    def build(cls, data: list[T], total: int, params: PageParams) -> "Page[T]":
        pages = math.ceil(total / params.limit) if total else 0
        return cls(
            data=data,
            meta=PageMeta(page=params.page, limit=params.limit, total=total, pages=pages),
        )
