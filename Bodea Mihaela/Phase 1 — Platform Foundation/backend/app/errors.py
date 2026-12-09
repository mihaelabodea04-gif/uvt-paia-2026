from __future__ import annotations

import logging
from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

logger = logging.getLogger("app.errors")


class ApiError(Exception):
    """Every failure leaves the API in the same envelope so the SPA needs one error handler."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or []


def error_body(code: str, message: str, details: list[dict[str, Any]] | None = None) -> dict:
    return {"error": {"code": code, "message": message, "details": details or []}}


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


async def api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
    body = error_body(exc.code, exc.message, exc.details)
    rid = _request_id(request)
    if rid:
        body["error"]["request_id"] = rid
    return JSONResponse(status_code=exc.status_code, content=body)


async def validation_error_handler(request: Request, exc) -> JSONResponse:  # noqa: ANN001
    details = [
        {"field": ".".join(str(part) for part in err.get("loc", ())), "message": err.get("msg", "")}
        for err in exc.errors()
    ]
    body = error_body("validation_error", "Invalid request.", details)
    rid = _request_id(request)
    if rid:
        body["error"]["request_id"] = rid
    return JSONResponse(status_code=422, content=body)


async def sqlalchemy_error_handler(request: Request, exc: SQLAlchemyError) -> JSONResponse:
    """Last-resort safety net: never leak SQL, table names or driver messages to a client.

    Domain handlers translate expected integrity violations into ApiError (e.g. email_taken); anything
    that reaches this point is a bug, so it is logged with the request id and reported as a generic 500.
    """
    rid = _request_id(request)
    logger.exception(
        "unhandled database error request_id=%s path=%s kind=%s",
        rid,
        request.url.path,
        type(exc).__name__,
    )
    status = 409 if isinstance(exc, IntegrityError) else 500
    code = "conflict" if status == 409 else "internal_error"
    message = (
        "The request conflicts with existing data."
        if status == 409
        else "An unexpected error occurred."
    )
    body = error_body(code, message)
    if rid:
        body["error"]["request_id"] = rid
    return JSONResponse(status_code=status, content=body)
