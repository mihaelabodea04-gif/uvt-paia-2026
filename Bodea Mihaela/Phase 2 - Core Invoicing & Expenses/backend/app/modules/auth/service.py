from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import Settings
from app.errors import ApiError
from app.models import (
    AuditLog,
    AuthToken,
    AuthTokenKind,
    User,
    Workspace,
    WorkspaceMember,
    WorkspaceRole,
)
from app.schemas.auth import AuthResponse, MeResponse, UserOut, WorkspaceOut
from app.schemas.common import normalise_email
from app.security.ratelimit import LoginRateLimiter
from app.security.tokens import (
    AccessTokenCodec,
    PasswordHasher,
    generate_opaque_token,
    hash_opaque_token,
    validate_password_policy,
)


_ONE_MINUTE = timedelta(minutes=1)
_ONE_DAY = timedelta(days=1)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _as_aware(value: datetime) -> datetime:
    # SQLite (tests) drops tzinfo; PostgreSQL returns aware values. Normalise before comparing.
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


class AuthService:
    def __init__(
        self,
        db: Session,
        settings: Settings,
        hasher: PasswordHasher,
        codec: AccessTokenCodec,
        limiter: LoginRateLimiter,
    ) -> None:
        self.db = db
        self.settings = settings
        self.hasher = hasher
        self.codec = codec
        self.limiter = limiter

    # ------------------------------------------------------------------ #
    # Registration
    # ------------------------------------------------------------------ #

    def register(
        self,
        *,
        email: str,
        password: str,
        full_name: str,
        business_name: str,
        base_currency: str,
        ip: str | None = None,
    ) -> tuple[AuthResponse, str]:
        """Create user + workspace + owner membership in one transaction.

        A user without a workspace is not a valid state in this product, so it can never exist,
        not even for a moment between two commits.
        """
        email = normalise_email(email)
        self._enforce_password_policy(password, field="password")

        if self.db.scalar(select(User.id).where(User.email == email)) is not None:
            raise ApiError(409, "email_taken", "An account with this email already exists.")

        now = _now()
        user = User(
            email=email,
            password_hash=self.hasher.hash(password),
            full_name=full_name,
            created_at=now,
            updated_at=now,
        )
        self.db.add(user)
        self.db.flush()

        workspace = Workspace(
            owner_id=user.id,
            business_name=business_name,
            base_currency=base_currency,
            fiscal_year_start_month=1,
            fiscal_year_start_day=1,
            created_at=now,
            updated_at=now,
        )
        self.db.add(workspace)
        self.db.flush()

        self.db.add(
            WorkspaceMember(
                workspace_id=workspace.id,
                user_id=user.id,
                role=WorkspaceRole.OWNER,
                created_at=now,
            )
        )

        self._audit(
            workspace_id=workspace.id,
            actor_id=user.id,
            action="workspace.created",
            entity_type="workspace",
            entity_id=workspace.id,
            ip=ip,
        )
        try:
            self.db.commit()
        except IntegrityError as exc:
            # Two concurrent registrations can both pass the check above; the UNIQUE index wins and
            # the loser must see the same 409 as a sequential duplicate, not a 500.
            self.db.rollback()
            if "email" in str(exc.orig).lower():
                raise ApiError(409, "email_taken", "An account with this email already exists.") from exc
            raise
        self.db.refresh(user)
        self.db.refresh(workspace)

        access_token, refresh_token = self._issue_pair(user, workspace, WorkspaceRole.OWNER)
        self.db.commit()
        body = self._auth_response(user, workspace, WorkspaceRole.OWNER, access_token, refresh_token)
        return body, refresh_token

    # ------------------------------------------------------------------ #
    # Login / refresh / logout
    # ------------------------------------------------------------------ #

    def login(self, *, email: str, password: str, ip: str | None = None) -> tuple[AuthResponse, str]:
        email = normalise_email(email)
        user = self.db.scalar(select(User).where(User.email == email))

        # Uniform failure: identical status/code/message whether the email exists or not.
        if user is None or not user.is_active or not self.hasher.verify(user.password_hash, password):
            raise ApiError(401, "invalid_credentials", "Email or password is incorrect.")

        membership = self._primary_membership(user)
        if membership is None:
            raise ApiError(403, "no_workspace", "Your account is not attached to a workspace.")

        if self.hasher.needs_rehash(user.password_hash):
            user.password_hash = self.hasher.hash(password)
        user.last_login_at = _now()

        workspace = self.db.get(Workspace, membership.workspace_id)
        assert workspace is not None
        access_token, refresh_token = self._issue_pair(user, workspace, membership.role)
        self._audit(
            workspace_id=workspace.id,
            actor_id=user.id,
            action="auth.login",
            entity_type="user",
            entity_id=user.id,
            ip=ip,
        )
        self.db.commit()
        body = self._auth_response(user, workspace, membership.role, access_token, refresh_token)
        return body, refresh_token

    def refresh(self, presented_token: str) -> tuple[str, str]:
        """Rotate a refresh token. Reuse of an already-rotated token burns the whole family."""
        row = self.db.scalar(
            select(AuthToken).where(
                AuthToken.token_hash == hash_opaque_token(presented_token),
                AuthToken.kind == AuthTokenKind.REFRESH,
            )
        )
        if row is None:
            raise ApiError(401, "invalid_refresh", "Refresh token is invalid.")

        now = _now()
        if row.revoked_at is not None:
            self.db.query(AuthToken).filter(
                AuthToken.family_id == row.family_id, AuthToken.revoked_at.is_(None)
            ).update({"revoked_at": now}, synchronize_session=False)
            self.db.commit()
            raise ApiError(401, "invalid_refresh", "Refresh token has been revoked.")

        if _as_aware(row.expires_at) <= now:
            raise ApiError(401, "invalid_refresh", "Refresh token has expired.")

        user = self.db.get(User, row.user_id)
        membership = self._primary_membership(user)
        if user is None or membership is None:
            raise ApiError(401, "invalid_refresh", "Membership is no longer valid.")

        workspace = self.db.get(Workspace, membership.workspace_id)
        assert workspace is not None

        row.revoked_at = now
        access_token, new_refresh = self._issue_pair(
            user, workspace, membership.role, family_id=row.family_id
        )
        self.db.commit()
        return access_token, new_refresh

    def logout(self, presented_token: str) -> None:
        row = self.db.scalar(
            select(AuthToken).where(AuthToken.token_hash == hash_opaque_token(presented_token))
        )
        if row is not None and row.revoked_at is None:
            row.revoked_at = _now()
            self.db.commit()

    # ------------------------------------------------------------------ #
    # Password reset
    # ------------------------------------------------------------------ #

    def request_password_reset(self, *, email: str) -> str | None:
        """Returns the raw reset token (logged locally / returned in tests) or None if unknown."""
        user = self.db.scalar(select(User).where(User.email == normalise_email(email)))
        if user is None or not user.is_active:
            return None  # caller still answers 202: no account enumeration

        raw = generate_opaque_token()
        now = _now()
        self.db.add(
            AuthToken(
                user_id=user.id,
                kind=AuthTokenKind.PASSWORD_RESET,
                token_hash=hash_opaque_token(raw),
                expires_at=now + _ONE_MINUTE * self.settings.password_reset_ttl_minutes,
                created_at=now,
            )
        )
        self.db.commit()
        return raw

    def reset_password(self, *, token: str, new_password: str) -> None:
        self._enforce_password_policy(new_password, field="new_password")

        row = self.db.scalar(
            select(AuthToken).where(
                AuthToken.token_hash == hash_opaque_token(token),
                AuthToken.kind == AuthTokenKind.PASSWORD_RESET,
            )
        )
        now = _now()
        if row is None or row.used_at is not None or _as_aware(row.expires_at) <= now:
            raise ApiError(400, "invalid_or_expired_token", "Reset link is invalid or has expired.")

        user = self.db.get(User, row.user_id)
        assert user is not None
        user.password_hash = self.hasher.hash(new_password)
        row.used_at = now

        # A password change invalidates every session.
        self.db.query(AuthToken).filter(
            AuthToken.user_id == user.id,
            AuthToken.kind == AuthTokenKind.REFRESH,
            AuthToken.revoked_at.is_(None),
        ).update({"revoked_at": now}, synchronize_session=False)

        self._audit(
            workspace_id=None,
            actor_id=user.id,
            action="auth.password_reset",
            entity_type="user",
            entity_id=user.id,
        )
        self.db.commit()

    # ------------------------------------------------------------------ #
    # Rate limiting
    # ------------------------------------------------------------------ #

    def ensure_not_rate_limited(self, ip: str | None, email: str) -> None:
        self.limiter.check(ip, email)

    def record_failed_login(self, ip: str | None, email: str) -> None:
        self.limiter.record_failure(ip, email)

    def clear_login_failures(self, ip: str | None, email: str) -> None:
        self.limiter.reset(ip, email)

    # ------------------------------------------------------------------ #
    # Read model
    # ------------------------------------------------------------------ #

    def describe(self, user: User, workspace_id: uuid.UUID, role: WorkspaceRole) -> MeResponse:
        workspace = self.db.get(Workspace, workspace_id)
        assert workspace is not None
        return MeResponse(
            user=_user_out(user),
            workspace=_workspace_out(workspace),
            role=role.value,
        )

    # ------------------------------------------------------------------ #
    # Internals
    # ------------------------------------------------------------------ #

    def _enforce_password_policy(self, password: str, *, field: str) -> None:
        problems = validate_password_policy(password)
        if problems:
            raise ApiError(
                422,
                "validation_error",
                "Password does not meet the policy.",
                [{"field": field, "message": problem} for problem in problems],
            )

    def _primary_membership(self, user: User | None) -> WorkspaceMember | None:
        if user is None:
            return None
        return self.db.scalar(
            select(WorkspaceMember)
            .where(WorkspaceMember.user_id == user.id, WorkspaceMember.revoked_at.is_(None))
            .order_by(WorkspaceMember.created_at.asc())
            .limit(1)
        )

    def _issue_pair(
        self,
        user: User,
        workspace: Workspace,
        role: WorkspaceRole,
        family_id: uuid.UUID | None = None,
    ) -> tuple[str, str]:
        now = _now()
        access_token = self.codec.encode(user_id=user.id, workspace_id=workspace.id, role=role.value)
        raw_refresh = generate_opaque_token()
        self.db.add(
            AuthToken(
                user_id=user.id,
                kind=AuthTokenKind.REFRESH,
                token_hash=hash_opaque_token(raw_refresh),
                family_id=family_id or uuid.uuid4(),
                expires_at=now + _ONE_DAY * self.settings.refresh_token_ttl_days,
                created_at=now,
            )
        )
        return access_token, raw_refresh

    def _auth_response(
        self,
        user: User,
        workspace: Workspace,
        role: WorkspaceRole,
        access_token: str,
        refresh_token: str,
    ) -> AuthResponse:
        return AuthResponse(
            access_token=access_token,
            expires_in=self.settings.access_token_ttl_minutes * 60,
            refresh_token=refresh_token,
            user=_user_out(user),
            workspace=_workspace_out(workspace),
            role=role.value,
        )

    def _audit(
        self,
        *,
        workspace_id: uuid.UUID | None,
        actor_id: uuid.UUID | None,
        action: str,
        entity_type: str,
        entity_id: uuid.UUID | None,
        ip: str | None = None,
    ) -> None:
        self.db.add(
            AuditLog(
                workspace_id=workspace_id,
                actor_user_id=actor_id,
                action=action,
                entity_type=entity_type,
                entity_id=entity_id,
                ip_address=ip,
                created_at=_now(),
            )
        )


def _user_out(user: User) -> UserOut:
    return UserOut(id=str(user.id), email=user.email, full_name=user.full_name)


def _workspace_out(workspace: Workspace) -> WorkspaceOut:
    return WorkspaceOut(
        id=str(workspace.id),
        business_name=workspace.business_name,
        base_currency=workspace.base_currency,
        fiscal_year_start_month=workspace.fiscal_year_start_month,
        fiscal_year_start_day=workspace.fiscal_year_start_day,
    )
