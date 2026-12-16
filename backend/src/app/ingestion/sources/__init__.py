"""ETL de cada font externa i registre per nom (el fan servir el scheduler i els endpoints /etl)."""
from app.ingestion.base import BaseETL
from app.ingestion.models import EtlSource
from app.ingestion.sources.mealdb import MealDbETL
from app.ingestion.sources.restcountries import CountriesETL

ETLS: dict[EtlSource, type[BaseETL]] = {
    "mealdb": MealDbETL,
    "countries": CountriesETL,
}

__all__ = ["ETLS", "CountriesETL", "MealDbETL"]
