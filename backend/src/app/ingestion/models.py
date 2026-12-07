"""Taules countries, meals, meal_ingredients, area_country_map, etl_runs."""
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Country(Base):
    """País de REST Countries, identificat pel codi ISO cca3."""

    __tablename__ = "countries"

    cca3: Mapped[str] = mapped_column(String(3), primary_key=True)
    name_common: Mapped[str] = mapped_column(String(100))
    name_official: Mapped[str] = mapped_column(String(200))
    region: Mapped[str | None] = mapped_column(String(50))
    subregion: Mapped[str | None] = mapped_column(String(80))
    population: Mapped[int] = mapped_column(BigInteger, default=0)
    area: Mapped[float | None] = mapped_column(Float)
    landlocked: Mapped[bool] = mapped_column(default=False)
    borders: Mapped[list[str]] = mapped_column(ARRAY(String(3)), default=list)
    demonym: Mapped[str | None] = mapped_column(String(80))
    capital: Mapped[str | None] = mapped_column(String(100))
    languages: Mapped[dict | None] = mapped_column(JSONB)

    content_hash: Mapped[str] = mapped_column(String(64))
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    __table_args__ = (Index(None, "region"),)


class Meal(Base):
    """Recepta de TheMealDB (només els camps rellevants per a l'analítica)."""

    __tablename__ = "meals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    name: Mapped[str] = mapped_column(String(200))
    category: Mapped[str | None] = mapped_column(String(50))
    area: Mapped[str | None] = mapped_column(String(50))
    thumbnail_url: Mapped[str | None] = mapped_column(String(300))
    tags: Mapped[list[str]] = mapped_column(ARRAY(String(50)), default=list)

    content_hash: Mapped[str] = mapped_column(String(64))
    # first_seen_at només s'omple en inserir (base de /analytics/catalog/growth)
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    # last_seen_at s'actualitza a cada execució de l'ETL
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    ingredients: Mapped[list["MealIngredient"]] = relationship(
        back_populates="meal", cascade="all, delete-orphan", passive_deletes=True
    )

    __table_args__ = (
        Index(None, "area"),
        Index(None, "category"),
    )


class MealIngredient(Base):
    """Ingredient normalitzat (minúscules, sense espais sobrants) d'una recepta."""

    __tablename__ = "meal_ingredients"

    meal_id: Mapped[int] = mapped_column(
        ForeignKey("meals.id", ondelete="CASCADE"), primary_key=True
    )
    ingredient: Mapped[str] = mapped_column(String(100), primary_key=True)
    measure: Mapped[str | None] = mapped_column(String(100))

    meal: Mapped[Meal] = relationship(back_populates="ingredients")

    __table_args__ = (Index(None, "ingredient"),)


class AreaCountryMap(Base):
    """Pont entre strArea de TheMealDB i cca3 de REST Countries."""

    __tablename__ = "area_country_map"

    area: Mapped[str] = mapped_column(String(50), primary_key=True)
    cca3: Mapped[str | None] = mapped_column(
        ForeignKey("countries.cca3", ondelete="SET NULL")
    )
    method: Mapped[str] = mapped_column(String(10), default="demonym")

    __table_args__ = (
        CheckConstraint("method IN ('demonym', 'manual')", name="method"),
    )


class EtlRun(Base):
    """Registre d'una execució d'ETL: inici, fi, comptadors i error."""

    __tablename__ = "etl_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source: Mapped[str] = mapped_column(String(20))
    trigger: Mapped[str] = mapped_column(String(10), default="scheduled")
    status: Mapped[str] = mapped_column(String(10), default="running")
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    fetched: Mapped[int] = mapped_column(Integer, default=0)
    stored: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (
        CheckConstraint("source IN ('mealdb', 'countries')", name="source"),
        CheckConstraint("trigger IN ('scheduled', 'manual')", name="trigger"),
        CheckConstraint("status IN ('running', 'success', 'failed')", name="status"),
        Index(None, "source", "started_at"),
    )