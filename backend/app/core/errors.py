import logging
from typing import Any

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

logger = logging.getLogger(__name__)


def error_response(
    request: Request, status: int, code: str, message: str, details: Any = None
) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={
            "error": {
                "code": code,
                "message": message,
                "request_id": request.state.request_id,
                "details": details,
            }
        },
        headers={"X-Request-ID": request.state.request_id},
    )


async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
    messages = {404: "Resource not found", 405: "Method not allowed", 503: "Service unavailable"}
    response = error_response(
        request,
        exc.status_code,
        f"http_{exc.status_code}",
        messages.get(exc.status_code, "Request could not be completed"),
    )
    for key, value in (exc.headers or {}).items():
        if key.lower() in {"allow", "www-authenticate", "retry-after"}:
            response.headers[key] = value
    return response


async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    details = [{"field": list(item["loc"]), "type": item["type"]} for item in exc.errors()]
    return error_response(request, 422, "validation_error", "Invalid request", details)


async def internal_error(request: Request, exc: Exception) -> JSONResponse:
    logger.error(
        "request_failed",
        extra={"request_id": request.state.request_id, "exception_type": type(exc).__name__},
    )
    return error_response(request, 500, "internal_error", "An unexpected error occurred")
