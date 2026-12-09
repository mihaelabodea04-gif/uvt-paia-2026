from __future__ import annotations

import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.config import Settings, get_settings
from app.errors import (
    ApiError,
    api_error_handler,
    error_body,
    sqlalchemy_error_handler,
    validation_error_handler,
)
from app.modules.auth.router import router as auth_router
from app.modules.clients.router import router as clients_router
from app.modules.expenses.router import router as expenses_router
from app.modules.invoices.router import router as invoices_router
from app.modules.workspace.router import router as workspace_router
from app.security.ratelimit import LoginRateLimiter
from app.security.tokens import AccessTokenCodec, PasswordHasher


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    settings.validate_for_env()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield

    app = FastAPI(
        title="Freelance Ledger API",
        version="0.2.0",
        description="Phase 2: foundation, authentication, workspace profile, clients, invoicing, PDF export, and expenses.",
        lifespan=lifespan,
    )

    # Dependencies are built once per app, not per request (Argon2 hasher construction is costly).
    app.state.settings = settings
    app.state.passwords = PasswordHasher(settings)
    app.state.tokens = AccessTokenCodec(settings)
    app.state.login_limiter = LoginRateLimiter(
        settings.rate_limit_login_attempts, settings.rate_limit_window_seconds
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-Request-Id", "Idempotency-Key"],
        expose_headers=["X-Request-Id"],
    )

    app.add_exception_handler(ApiError, api_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(SQLAlchemyError, sqlalchemy_error_handler)

    @app.middleware("http")
    async def request_context(request: Request, call_next):  # noqa: ANN001, ANN202
        """Give every request an id (echoed back) so a user report maps to one log line."""
        incoming = request.headers.get("x-request-id")
        request.state.request_id = incoming if incoming and len(incoming) <= 64 else uuid.uuid4().hex
        response = await call_next(request)
        response.headers["X-Request-Id"] = request.state.request_id
        return response

    @app.middleware("http")
    async def write_guard(request: Request, call_next):  # noqa: ANN001, ANN202
        """Deny-by-default: accountant (read-only) members may only use GET/HEAD/OPTIONS.

        This is the second line of defence behind the explicit `require_owner` dependencies, so a
        new write endpoint is safe unless it is deliberately opted out of RBAC.
        """
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            auth_header = request.headers.get("authorization", "")
            if auth_header.lower().startswith("bearer "):
                token = auth_header.split(" ", 1)[1].strip()
                codec: AccessTokenCodec = app.state.tokens
                try:
                    claims = codec.decode(token)
                except Exception:  # noqa: BLE001 - invalid tokens are handled by dependencies
                    claims = None
                if claims and claims.get("role") == "accountant":
                    path = request.url.path
                    # Accountants may still log out / refresh their own session.
                    allowed = path.startswith("/api/auth/")
                    if not allowed:
                        return JSONResponse(
                            status_code=403,
                            content=error_body(
                                "read_only_role", "This role has read-only access."
                            ),
                        )
        return await call_next(request)

    @app.get("/healthz", tags=["meta"])
    def healthz() -> dict:
        return {"status": "ok", "env": settings.env}

    app.include_router(auth_router)
    app.include_router(workspace_router)
    app.include_router(clients_router)
    app.include_router(invoices_router)
    app.include_router(expenses_router)
    return app


app = create_app()
