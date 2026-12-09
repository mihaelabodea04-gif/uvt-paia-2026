from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query, Request, Response, status

from app.middleware.request_context import client_ip
from app.modules.expenses.service import DEFAULT_LIMIT, MAX_LIMIT, ExpenseService
from app.schemas.common import Page
from app.schemas.expense import ExpenseCreate, ExpenseOut, ExpensePatch, ExpenseSummaryOut
from app.security.dependencies import CurrentUserContext, DbSession, OwnerContext

router = APIRouter(prefix="/api/expenses", tags=["expenses"])


@router.get("", response_model=Page[ExpenseOut])
def list_expenses(
    ctx: CurrentUserContext,
    db: DbSession,
    q: Annotated[str | None, Query(max_length=200)] = None,
    category: Annotated[str | None, Query(max_length=80)] = None,
    is_deductible: bool | None = None,
    date_from: Annotated[date | None, Query(alias="from")] = None,
    date_to: Annotated[date | None, Query(alias="to")] = None,
    cursor: Annotated[str | None, Query(max_length=512)] = None,
    limit: Annotated[int, Query(ge=1, le=MAX_LIMIT)] = DEFAULT_LIMIT,
) -> Page[ExpenseOut]:
    items, next_cursor = ExpenseService(db, ctx.workspace_id).list(
        q=q,
        category=category,
        is_deductible=is_deductible,
        date_from=date_from,
        date_to=date_to,
        cursor=cursor,
        limit=limit,
    )
    return Page[ExpenseOut](items=items, next_cursor=next_cursor)


@router.get("/summary", response_model=ExpenseSummaryOut)
def expense_summary(ctx: CurrentUserContext, db: DbSession) -> ExpenseSummaryOut:
    return ExpenseService(db, ctx.workspace_id).summary()


@router.post("", status_code=status.HTTP_201_CREATED, response_model=ExpenseOut)
def create_expense(
    payload: ExpenseCreate, request: Request, db: DbSession, ctx: OwnerContext
) -> ExpenseOut:
    return ExpenseService(db, ctx.workspace_id).create(
        payload, actor_id=ctx.user.id, ip=client_ip(request)
    )


@router.get("/{expense_id}", response_model=ExpenseOut)
def get_expense(expense_id: uuid.UUID, ctx: CurrentUserContext, db: DbSession) -> ExpenseOut:
    return ExpenseService(db, ctx.workspace_id).get(expense_id)


@router.patch("/{expense_id}", response_model=ExpenseOut)
def patch_expense(
    expense_id: uuid.UUID, payload: ExpensePatch, request: Request, db: DbSession, ctx: OwnerContext
) -> ExpenseOut:
    return ExpenseService(db, ctx.workspace_id).update(
        expense_id, payload, actor_id=ctx.user.id, ip=client_ip(request)
    )


@router.delete("/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_expense(
    expense_id: uuid.UUID, request: Request, db: DbSession, ctx: OwnerContext
) -> Response:
    ExpenseService(db, ctx.workspace_id).delete(
        expense_id, actor_id=ctx.user.id, ip=client_ip(request)
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
