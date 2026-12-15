"""structlog setup in JSON; request_id contextvar; filter that removes passwords/tokens."""
import logging
from typing import Any

import structlog

from app.config import settings

# Keys that must never reach a log, wherever they are inside the event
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


# Recursively replaces the values of sensitive keys with "[REDACTED]".
def _redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            k: "[REDACTED]" if str(k).lower() in SENSITIVE_KEYS else _redact(v)
            for k, v in value.items()
        }
    if isinstance(value, list | tuple):
        return [_redact(v) for v in value]
    return value


# structlog processor: hides passwords and tokens before the log is written.
def redact_sensitive(_logger: Any, _method: str, event_dict: dict[str, Any]) -> dict[str, Any]:
    return _redact(event_dict)


# Configures structlog so each line is a JSON with timestamp, level, event and request_id.
# uvicorn's access log is disabled: it is plain text and our middleware already logs each request.
# merge_contextvars adds the request_id and user_id of the request.
def setup_logging() -> None:
    logging.basicConfig(format="%(message)s", level=settings.log_level)
    logging.getLogger("uvicorn.access").disabled = True
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True, key="timestamp"),
            structlog.processors.format_exc_info,
            redact_sensitive,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.getLevelName(settings.log_level)),
        cache_logger_on_first_use=True,
    )
