from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import ApiError
from app.models import User, WorkspaceMember, WorkspaceRole
from app.security.tokens import AccessTokenCodec, TokenError

_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class CurrentContext:
    """Everything an authorized handler needs: who, which tenant, which role.

    Handlers must scope every query by ctx.workspace_id - never by a request parameter.
    """

    user: User
    workspace_id: uuid.UUID
    role: WorkspaceRole

    @property
    def is_owner(self) -> bool:
        return self.role is WorkspaceRole.OWNER


def get_token_codec(request: Request) -> AccessTokenCodec:
    return request.app.state.tokens


DbSession = Annotated[Session, Depends(get_db)]


def get_current_context(
    request: Request,
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)] = None,
) -> CurrentContext:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise ApiError(401, "not_authenticated", "Missing bearer token.")

    codec: AccessTokenCodec = request.app.state.tokens
    try:
        claims = codec.decode(credentials.credentials)
    except TokenError:
        raise ApiError(401, "invalid_token", "Access token is invalid or expired.")

    try:
        user_id = uuid.UUID(claims["sub"])
        workspace_id = uuid.UUID(claims["ws"])
        role = WorkspaceRole(claims["role"])
    except (KeyError, ValueError):
        raise ApiError(401, "invalid_token", "Access token payload is malformed.")

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise ApiError(401, "invalid_token", "Account is not active.")

    membership = db.scalar(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == user_id,
            WorkspaceMember.revoked_at.is_(None),
        )
    )
    if membership is None or membership.role is not role:
        raise ApiError(401, "invalid_token", "Membership is no longer valid.")

    return CurrentContext(user=user, workspace_id=workspace_id, role=role)


CurrentUserContext = Annotated[CurrentContext, Depends(get_current_context)]


def require_owner(ctx: CurrentUserContext) -> CurrentContext:
    # Explicit guard for write routes. The deny-by-default middleware in app/main.py is the
    # second line of defence, so a forgotten dependency cannot grant a write to an accountant.
    if not ctx.is_owner:
        raise ApiError(403, "read_only_role", "This role has read-only access.")
    return ctx


OwnerContext = Annotated[CurrentContext, Depends(require_owner)]
