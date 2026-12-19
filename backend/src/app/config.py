"""Configuració de l'aplicació llegida de variables d'entorn (.env)."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Totes les variables de .env.example, amb tipus i valors per defecte."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # BD (MongoDB replica set) i Redis
    mongodb_url: str
    mongodb_db: str = "mappetit"
    redis_url: str = "redis://redis:6379/0"

    # JWT
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    access_token_ttl_minutes: int = 15
    refresh_token_ttl_days: int = 7

    # Admin inicial
    bootstrap_admin_username: str = "admin"
    bootstrap_admin_password: str

    # APIs externes
    mealdb_base_url: str = "https://www.themealdb.com/api/json/v1/1"
    countries_base_url: str = "https://api.restcountries.com"
    countries_api_key: str
    http_timeout_seconds: float = 10.0
    http_max_retries: int = 4
    mealdb_min_interval_seconds: float = 1.0

    # Planificació dels ETL (cron)
    etl_mealdb_cron: str = "0 */12 * * *"
    etl_countries_cron: str = "0 3 * * *"
    # Desactivat als tests: el scheduler no ha de cridar les APIs reals
    etl_scheduler_enabled: bool = True

    # Cache Redis de /analytics/similarity: segons de vida de cada entrada (0 la desactiva)
    analytics_cache_ttl_seconds: int = 21600

    # CORS i logs
    cors_origins: str = "http://localhost:5173"
    log_level: str = "INFO"

    @property
    def cors_origins_list(self) -> list[str]:
        """Orígens CORS com a llista."""
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    """Retorna la configuració (es llegeix una sola vegada)."""
    return Settings()


settings = get_settings()