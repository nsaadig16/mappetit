"""SINGLE error format {error: {code, message, details, request_id}} + exception handlers."""
from enum import StrEnum
from typing import Any

import structlog
from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException


# Closed list of the API error codes.
class ErrorCode(StrEnum):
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

# 500s skip the middleware: the header is added here so that it is always present.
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
        headers = {**(headers or {}), "X-Request-ID": request_id}
    return JSONResponse(status_code=status_code, content=body, headers=headers)

# Registers all the error handlers on the app.
def RegisterExceptionHandlers(app):
    app.add_exception_handler(HTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)

# Turns an AppError into the single format, with the code chosen by whoever raised it.
async def app_error_handler(request: Request, exception: AppError) -> JSONResponse:
    return error_response(request, exception.status_code, exception.code, exception.message, exception.details, exception.headers)

# Any unexpected error: generic 500 for the client, traceback only in the log.
async def unhandled_exception_handler(request: Request, exception: Exception) -> JSONResponse:
    structlog.get_logger().exception("unhandled_exception", path=request.url.path)
    return error_response(request, 500, ErrorCode.INTERNAL_ERROR, "Internal server error")

# Turns any HTTPException into the single format.
async def http_exception_handler(request: Request, exception: HTTPException) -> JSONResponse:
    code = STATUS_TO_CODE.get(exception.status_code, ErrorCode.INTERNAL_ERROR)
    return error_response(request, exception.status_code, code, str(exception.detail), headers=exception.headers)

# Turns validation errors into a 400 with the list of wrong fields.
async def validation_exception_handler(request: Request, exception: RequestValidationError) -> JSONResponse:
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