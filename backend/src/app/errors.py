"""Format d'error ÚNIC {error: {code, message, details, request_id}} + exception handlers."""
from enum import StrEnum
from typing import Any

import structlog
from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException


class ErrorCode(StrEnum):
    """Llista tancada de codis d'error de l'API."""

    VALIDATION_ERROR = "VALIDATION_ERROR"
    INVALID_CREDENTIALS = "INVALID_CREDENTIALS"
    TOKEN_EXPIRED = "TOKEN_EXPIRED"
    FORBIDDEN = "FORBIDDEN"
    NOT_FOUND = "NOT_FOUND"
    CONFLICT = "CONFLICT"
    SOURCE_UNAVAILABLE = "SOURCE_UNAVAILABLE"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class AppError(Exception):
    def __init__(self, status_code: int, code: ErrorCode, message: str, details: Any = None, headers: dict[str, str] | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details
        self.headers = headers


STATUS_TO_CODE: dict[int, ErrorCode] = {
    400: ErrorCode.VALIDATION_ERROR,
    401: ErrorCode.INVALID_CREDENTIALS,
    403: ErrorCode.FORBIDDEN,
    404: ErrorCode.NOT_FOUND,
    409: ErrorCode.CONFLICT,
    503: ErrorCode.SOURCE_UNAVAILABLE,
}

def error_response(request: Request, status_code: int, code: ErrorCode, message: str, details: Any = None, headers: dict[str, str] | None = None) -> JSONResponse:
    request_id = getattr(request.state, "request_id", None)
    body = {
        "error": {
            "code": code,
            "message": message,
            "details": details,
            "request_id": request_id,
        }
    }
    if request_id:
        # Els 500 no passen pel middleware: la capçalera s'afegeix aquí perquè hi sigui sempre
        headers = {**(headers or {}), "X-Request-ID": request_id}
    return JSONResponse(status_code=status_code, content=body, headers=headers)

def RegisterExceptionHandlers(app):
    """Registra tots els gestors d'errors a l'app."""
    app.add_exception_handler(HTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)

async def app_error_handler(request: Request, exception: AppError) -> JSONResponse:
    """Tradueix un AppError al format únic, amb el codi que ha triat qui l'ha llançat."""
    return error_response(request, exception.status_code, exception.code, exception.message, exception.details, exception.headers)

async def unhandled_exception_handler(request: Request, exception: Exception) -> JSONResponse:
    """Qualsevol error no previst: 500 genèric al client i la traça només al log."""
    structlog.get_logger().exception("unhandled_exception", path=request.url.path)
    return error_response(request, 500, ErrorCode.INTERNAL_ERROR, "Internal server error")

async def http_exception_handler(request: Request, exception: HTTPException) -> JSONResponse:
    """Tradueix qualsevol HTTPException al format únic."""
    code = STATUS_TO_CODE.get(exception.status_code, ErrorCode.INTERNAL_ERROR)
    return error_response(request, exception.status_code, code, str(exception.detail), headers=exception.headers)

async def validation_exception_handler(request: Request, exception: RequestValidationError) -> JSONResponse:
    """Tradueix els errors de validació a un 400 amb la llista de camps erronis."""
    details = []
    for error in exception.errors():
        location = error["loc"]
        path = [str(part) for part in location[1:]]
        if path:
            field = ".".join(path)
        else:
            field = str(location[0])
        details.append({"field": field, "issue": error["msg"]})
    return error_response(request, 400, ErrorCode.VALIDATION_ERROR, "Invalid request", details=details)