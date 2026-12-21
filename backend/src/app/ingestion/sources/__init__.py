"""ETL of each external source and registry by name (used by the scheduler and the /etl endpoints)."""
from app.ingestion.base import BaseETL
from app.ingestion.models import EtlSource
from app.ingestion.sources.mealdb import MealDbETL
from app.ingestion.sources.restcountries import CountriesETL

ETLS: dict[EtlSource, type[BaseETL]] = {
    "mealdb": MealDbETL,
    "countries": CountriesETL,
}

__all__ = ["ETLS", "CountriesETL", "MealDbETL"]
