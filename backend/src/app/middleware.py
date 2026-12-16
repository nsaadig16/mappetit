"""Middleware: creates/propagates X-Request-ID and records each request in request_log."""
import re
import time
import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

import structlog
from fastapi import Request, Response

from app.admin.models import RequestLog
from app.admin.service import record_request
from app.database import db

logger = structlog.get_logger()

# The client's id is only accepted if short and without odd characters (avoids log injection)
_VALID_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


# Gives the request a request_id, binds it to all its logs and returns it in X-Request-ID.
# Logs the route template (/users/{user_id}), not the real path, so that statistics group well.
async def request_id_middleware(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    incoming = request.headers.get("X-Request-ID", "")
    request_id = incoming if _VALID_REQUEST_ID.match(incoming) else uuid.uuid4().hex
    request.state.request_id = request_id
    structlog.contextvars.clear_contextvars()
    structlog.contextvars.bind_contextvars(request_id=request_id)

    start = time.perf_counter()
    response = await call_next(request)
    route = request.scope.get("route")
    logger.info(
        "request",
        method=request.method,
        path=getattr(route, "path", request.url.path),
        status=response.status_code,
        user_id=getattr(request.state, "user_id", None),
        duration_ms=round((time.perf_counter() - start) * 1000, 1),
    )
    response.headers["X-Request-ID"] = request_id
    return response


# Records the request in request_log (GET /admin/usage). An unhandled exception counts as a 500.
# URLs that match no route are grouped together: otherwise each wrong URL would be a new endpoint.
async def usage_middleware(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    start = time.perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        record_request(
            db,
            RequestLog(
                method=request.method,
                path=getattr(request.scope.get("route"), "path", "(unmatched)"),
                status=status,
                user_id=getattr(request.state, "user_id", None),
                duration_ms=round((time.perf_counter() - start) * 1000, 1),
                at=datetime.now(UTC),
            ),
        )
