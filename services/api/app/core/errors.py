"""Consistent error responses: {"error": {"code", "message", "request_id"}}."""

import logging
import uuid
from collections.abc import Mapping
from datetime import datetime

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response
from starlette.types import ASGIApp

logger = logging.getLogger(__name__)

REQUEST_ID_HEADER = "X-Request-ID"


def _request_id(request: Request) -> str:
    return str(getattr(request.state, "request_id", "unknown"))


def error_response(
    request: Request,
    status: int,
    code: str,
    message: str,
    headers: Mapping[str, str] | None = None,
    retry_at: datetime | None = None,
) -> JSONResponse:
    request_id = _request_id(request)
    error = {"code": code, "message": message, "request_id": request_id}
    if retry_at is not None:
        error["retry_at"] = retry_at.isoformat()
    return JSONResponse(
        status_code=status,
        content={"error": error},
        headers={REQUEST_ID_HEADER: request_id, **(headers or {})},
    )


class ApiError(Exception):
    """Raise from a route to return a specific error code and friendly message."""

    def __init__(
        self,
        status: int,
        code: str,
        message: str,
        headers: Mapping[str, str] | None = None,
        retry_at: datetime | None = None,
    ) -> None:
        super().__init__(code)
        self.headers = headers
        self.retry_at = retry_at
        self.status = status
        self.code = code
        self.message = message


class RequestIdMiddleware(BaseHTTPMiddleware):
    """Gives every request a random ID (X-Request-ID) and every response secure headers."""

    def __init__(self, app: ASGIApp, https_only: bool = False) -> None:
        super().__init__(app)
        self.https_only = https_only

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        # We generate our own ID instead of trusting a client-supplied one.
        request.state.request_id = uuid.uuid4().hex
        response = await call_next(request)
        response.headers[REQUEST_ID_HEADER] = request.state.request_id
        # Basic secure headers. The API serves JSON only.
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("X-Frame-Options", "DENY")
        if request.url.path not in {"/docs", "/redoc"}:
            response.headers.setdefault(
                "Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'"
            )
        if self.https_only:
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
        return response


async def _api_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, ApiError)  # noqa: S101
    return error_response(
        request, exc.status, exc.code, exc.message, headers=exc.headers, retry_at=exc.retry_at
    )


async def _http_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, StarletteHTTPException)  # noqa: S101
    code = "not_found" if exc.status_code == 404 else "http_error"
    return error_response(request, exc.status_code, code, str(exc.detail))


async def _validation_error(request: Request, exc: Exception) -> JSONResponse:
    return error_response(
        request, 422, "invalid_request", "The request was not valid. Check the fields and retry."
    )


async def _unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    # Log the type only: exception messages could contain user data.
    logger.error("Unhandled error %s (request %s)", type(exc).__name__, _request_id(request))
    return error_response(
        request, 500, "internal_error", "Something went wrong on our side. Please try again."
    )


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, _api_error)
    app.add_exception_handler(StarletteHTTPException, _http_error)
    app.add_exception_handler(RequestValidationError, _validation_error)
    app.add_exception_handler(Exception, _unexpected_error)
