from __future__ import annotations

from fastapi import APIRouter, Request, Response, status

from app.config import Settings
from app.errors import ApiError
from app.middleware.request_context import client_ip
from app.modules.auth.service import AuthService
from app.schemas.auth import (
    AuthResponse,
    LoginRequest,
    MeResponse,
    PasswordForgotRequest,
    PasswordForgotResponse,
    PasswordResetRequest,
    RefreshRequest,
    RegisterRequest,
    TokenPairOut,
)
from app.security.dependencies import CurrentUserContext, DbSession

router = APIRouter(prefix="/api/auth", tags=["auth"])

REFRESH_COOKIE = "refresh_token"

# Non-HttpOnly marker so the SPA can tell whether a session may exist without calling /auth/refresh
# (and logging a needless 401 in the browser console on every anonymous page load).
# It carries no secret — the real token stays HttpOnly.
SESSION_HINT_COOKIE = "has_session"


def _client_ip(request: Request) -> str | None:
    return client_ip(request)


def _service(request: Request, db: DbSession) -> AuthService:
    state = request.app.state
    return AuthService(db, state.settings, state.passwords, state.tokens, state.login_limiter)


def _set_refresh_cookie(response: Response, settings: Settings, refresh_token: str) -> None:
    max_age = settings.refresh_token_ttl_days * 86400
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=refresh_token,
        max_age=max_age,
        httponly=True,
        secure=settings.env != "local",
        samesite="lax",
        path="/api/auth",
    )
    response.set_cookie(
        key=SESSION_HINT_COOKIE,
        value="1",
        max_age=max_age,
        httponly=False,
        secure=settings.env != "local",
        samesite="lax",
        path="/",
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(REFRESH_COOKIE, path="/api/auth")
    response.delete_cookie(SESSION_HINT_COOKIE, path="/")


def _session(request: Request, db: DbSession) -> AuthService:
    if not hasattr(request.state, "auth"):
        request.state.auth = _service(request, db)
    return request.state.auth


@router.post("/register", status_code=status.HTTP_201_CREATED, response_model=AuthResponse)
def register(payload: RegisterRequest, request: Request, db: DbSession, response: Response) -> AuthResponse:
    service = _session(request, db)
    service.ensure_not_rate_limited(_client_ip(request), payload.email)
    result, refresh_token = service.register(
        email=payload.email,
        password=payload.password,
        full_name=payload.full_name,
        business_name=payload.business_name,
        base_currency=payload.base_currency,
        ip=_client_ip(request),
    )
    _set_refresh_cookie(response, request.app.state.settings, refresh_token)
    return result


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, request: Request, db: DbSession, response: Response) -> AuthResponse:
    service = _session(request, db)
    service.ensure_not_rate_limited(_client_ip(request), payload.email)
    try:
        result, refresh_token = service.login(
            email=payload.email, password=payload.password, ip=_client_ip(request)
        )
    except ApiError:
        service.record_failed_login(_client_ip(request), payload.email)
        raise
    service.clear_login_failures(_client_ip(request), payload.email)
    _set_refresh_cookie(response, request.app.state.settings, refresh_token)
    return result


@router.post("/refresh", response_model=TokenPairOut)
def refresh(
    request: Request, db: DbSession, response: Response, payload: RefreshRequest | None = None
) -> TokenPairOut:
    presented = (payload.refresh_token if payload else None) or request.cookies.get(REFRESH_COOKIE)
    if not presented:
        raise ApiError(401, "invalid_refresh", "Refresh token is missing.")

    access_token, new_refresh = _session(request, db).refresh(presented)
    _set_refresh_cookie(response, request.app.state.settings, new_refresh)
    return TokenPairOut(
        access_token=access_token,
        expires_in=request.app.state.settings.access_token_ttl_minutes * 60,
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, db: DbSession, response: Response, payload: RefreshRequest | None = None) -> Response:
    presented = (payload.refresh_token if payload else None) or request.cookies.get(REFRESH_COOKIE)
    if presented:
        _session(request, db).logout(presented)
    _clear_refresh_cookie(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.post("/password/forgot", status_code=status.HTTP_202_ACCEPTED, response_model=PasswordForgotResponse)
def forgot_password(payload: PasswordForgotRequest, request: Request, db: DbSession) -> PasswordForgotResponse:
    raw = _session(request, db).request_password_reset(email=payload.email)
    settings: Settings = request.app.state.settings
    if raw is not None:
        # Email delivery is a NotificationPort in later phases; local/test mode logs the token.
        print(f"[password-reset] token for {payload.email}: {raw}")
    # Never returned outside local/test: in production the token only travels by email.
    return PasswordForgotResponse(reset_token=raw if settings.env in ("local", "test") else None)


@router.post("/password/reset", status_code=status.HTTP_204_NO_CONTENT)
def reset_password(payload: PasswordResetRequest, request: Request, db: DbSession) -> Response:
    _session(request, db).reset_password(token=payload.token, new_password=payload.new_password)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me", response_model=MeResponse)
def me(ctx: CurrentUserContext, request: Request, db: DbSession) -> MeResponse:
    return _session(request, db).describe(ctx.user, ctx.workspace_id, ctx.role)

