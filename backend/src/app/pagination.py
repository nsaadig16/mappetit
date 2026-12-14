"""Paràmetres page/limit validats i esquema Page[T] reutilitzable."""
import math
from dataclasses import dataclass

from fastapi import Query
from pydantic import BaseModel

MAX_LIMIT = 100


@dataclass
class PageParams:
    """Paràmetres ?page=&limit= (per defecte 1/20, màx. 100); un valor fora de rang dona 400."""

    page: int = Query(1, ge=1, description="Número de pàgina (comença per 1)")
    limit: int = Query(20, ge=1, le=MAX_LIMIT, description="Elements per pàgina (màx. 100)")

    @property
    def skip(self) -> int:
        """Quants documents cal saltar a MongoDB (`.skip()`)."""
        return (self.page - 1) * self.limit


class PageMeta(BaseModel):
    """Metadades de paginació: pàgina, mida, total d'elements i total de pàgines."""

    page: int
    limit: int
    total: int
    pages: int


class Page[T](BaseModel):
    """Llista paginada `{data, meta}` (/users, /etl/*/history...)."""

    data: list[T]
    meta: PageMeta

    @classmethod
    def build(cls, data: list[T], total: int, params: PageParams) -> "Page[T]":
        """Munta la resposta; una pàgina fora de rang retorna data buida (200), no un error."""
        pages = math.ceil(total / params.limit) if total else 0
        return cls(
            data=data,
            meta=PageMeta(page=params.page, limit=params.limit, total=total, pages=pages),
        )
