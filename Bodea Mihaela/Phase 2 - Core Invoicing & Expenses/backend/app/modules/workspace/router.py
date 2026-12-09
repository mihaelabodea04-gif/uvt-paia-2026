from __future__ import annotations

from fastapi import APIRouter, Request

from app.middleware.request_context import client_ip
from app.modules.workspace.service import WorkspaceService
from app.schemas.workspace import WorkspaceOut, WorkspacePatch
from app.security.dependencies import CurrentUserContext, DbSession, OwnerContext

router = APIRouter(prefix="/api/workspace", tags=["workspace"])


def _ip(request: Request) -> str | None:
    return client_ip(request)


@router.get("", response_model=WorkspaceOut)
def get_workspace(ctx: CurrentUserContext, db: DbSession) -> WorkspaceOut:
    return WorkspaceService(db).get(ctx.workspace_id, ctx.role)


@router.patch("", response_model=WorkspaceOut)
def patch_workspace(
    payload: WorkspacePatch, request: Request, db: DbSession, ctx: OwnerContext
) -> WorkspaceOut:
    return WorkspaceService(db).update(
        workspace_id=ctx.workspace_id,
        actor_id=ctx.user.id,
        role=ctx.role,
        patch=payload,
        ip=_ip(request),
    )

