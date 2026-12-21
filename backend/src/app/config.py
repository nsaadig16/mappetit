"""Application settings read from environment variables (.env)."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All the variables of .env.example, with types and default values."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # DB (MongoDB replica set) and Redis
    mongodb_url: str
    mongodb_db: str = "mappetit"
    redis_url: str = "redis://redis:6379/0"

    # JWT
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    access_token_ttl_minutes: int = 15
    refresh_token_ttl_days: int = 7

    # Initial admin
    bootstrap_admin_username: str = "admin"
    bootstrap_admin_password: str

    # External APIs
    mealdb_base_url: str = "https://www.themealdb.com/api/json/v1/1"
    countries_base_url: str = "https://api.restcountries.com"
    countries_api_key: str
    http_timeout_seconds: float = 10.0
    http_max_retries: int = 4
    mealdb_min_interval_seconds: float = 1.0

    # ETL scheduling (cron)
    etl_mealdb_cron: str = "0 */12 * * *"
    etl_countries_cron: str = "0 3 * * *"
    # Disabled in the tests: the scheduler must not call the real APIs
    etl_scheduler_enabled: bool = True

    # Redis cache of /analytics/similarity: lifetime of each entry in seconds (0 disables it)
    analytics_cache_ttl_seconds: int = 21600

    # CORS and logs
    cors_origins: str = "http://localhost:5173"
    log_level: str = "INFO"

    @property
    def cors_origins_list(self) -> list[str]:
        """CORS origins as a list."""
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    """Returns the settings (read only once)."""
    return Settings()


settings = get_settings()