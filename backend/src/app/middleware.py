"""Middleware: genera/propaga X-Request-ID i registra cada petició a request_log."""
import re
import time
import uuid
from collections.abc import Awaitable, Callable

import structlog
from fastapi import Request, Response

logger = structlog.get_logger()

# Només s'accepta l'id del client si és curt i sense caràcters estranys (evita injectar text als logs)
_VALID_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


async def request_id_middleware(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Assigna un request_id a la petició, el lliga a tots els seus logs i el retorna a X-Request-ID."""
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
        # Plantilla de la ruta (/users/{user_id}), no la ruta real: les estadístiques agrupen bé
        path=getattr(route, "path", request.url.path),
        status=response.status_code,
        user_id=getattr(request.state, "user_id", None),
        duration_ms=round((time.perf_counter() - start) * 1000, 1),
    )
    response.headers["X-Request-ID"] = request_id
    return response
