from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Request, Response, status

from app.middleware.request_context import client_ip
from app.modules.clients.service import DEFAULT_LIMIT, MAX_LIMIT, ClientService
from app.schemas.client import ClientCreate, ClientOut, ClientPatch
from app.schemas.common import Page
from app.security.dependencies import CurrentUserContext, DbSession, OwnerContext

router = APIRouter(prefix="/api/clients", tags=["clients"])


def _ip(request: Request) -> str | None:
    return client_ip(request)


@router.get("", response_model=Page[ClientOut])
def list_clients(
    ctx: CurrentUserContext,
    db: DbSession,
    q: Annotated[str | None, Query(max_length=200)] = None,
    cursor: Annotated[str | None, Query(max_length=512)] = None,
    limit: Annotated[int, Query(ge=1, le=MAX_LIMIT)] = DEFAULT_LIMIT,
    include_deleted: bool = False,
) -> Page[ClientOut]:
    items, next_cursor = ClientService(db, ctx.workspace_id).list(
        q=q,
        cursor=cursor,
        limit=limit,
        include_deleted=include_deleted,
        role=ctx.role,
    )
    return Page[ClientOut](items=items, next_cursor=next_cursor)


@router.post("", status_code=status.HTTP_201_CREATED, response_model=ClientOut)
def create_client(payload: ClientCreate, request: Request, db: DbSession, ctx: OwnerContext) -> ClientOut:
    return ClientService(db, ctx.workspace_id).create(
        payload, actor_id=ctx.user.id, ip=_ip(request)
    )


@router.get("/{client_id}", response_model=ClientOut)
def get_client(client_id: uuid.UUID, ctx: CurrentUserContext, db: DbSession) -> ClientOut:
    return ClientService(db, ctx.workspace_id).get(client_id)


@router.patch("/{client_id}", response_model=ClientOut)
def patch_client(
    client_id: uuid.UUID, payload: ClientPatch, request: Request, db: DbSession, ctx: OwnerContext
) -> ClientOut:
    return ClientService(db, ctx.workspace_id).update(
        client_id, payload, actor_id=ctx.user.id, ip=_ip(request)
    )


@router.delete("/{client_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_client(client_id: uuid.UUID, request: Request, db: DbSession, ctx: OwnerContext) -> Response:
    ClientService(db, ctx.workspace_id).delete(client_id, actor_id=ctx.user.id, ip=_ip(request))
    return Response(status_code=status.HTTP_204_NO_CONTENT)

