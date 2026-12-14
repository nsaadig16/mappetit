"""Configuració de structlog en JSON; contextvar request_id; filtre que elimina passwords/tokens."""
import logging
from typing import Any

import structlog

from app.config import settings

# Claus que mai poden arribar a un log, estiguin on estiguin dins de l'esdeveniment
SENSITIVE_KEYS = {
    "password",
    "password_hash",
    "token",
    "access_token",
    "refresh_token",
    "authorization",
    "jwt_secret",
    "api_key",
    "countries_api_key",
}


def _redact(value: Any) -> Any:
    """Substitueix recursivament els valors de les claus sensibles per "[REDACTED]"."""
    if isinstance(value, dict):
        return {
            k: "[REDACTED]" if str(k).lower() in SENSITIVE_KEYS else _redact(v)
            for k, v in value.items()
        }
    if isinstance(value, list | tuple):
        return [_redact(v) for v in value]
    return value


def redact_sensitive(_logger: Any, _method: str, event_dict: dict[str, Any]) -> dict[str, Any]:
    """Processador de structlog: amaga contrasenyes i tokens abans d'escriure el log."""
    return _redact(event_dict)


def setup_logging() -> None:
    """Configura structlog perquè cada línia sigui un JSON amb timestamp, level, event i request_id."""
    logging.basicConfig(format="%(message)s", level=settings.log_level)
    # La línia de cada petició la fa el nostre middleware (en JSON); la d'uvicorn seria text pla
    logging.getLogger("uvicorn.access").disabled = True
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,  # afegeix request_id i user_id de la petició
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True, key="timestamp"),
            structlog.processors.format_exc_info,
            redact_sensitive,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.getLevelName(settings.log_level)),
        cache_logger_on_first_use=True,
    )
