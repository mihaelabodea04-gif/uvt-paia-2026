from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Request, Response, status

from app.middleware.request_context import client_ip
from app.modules.invoices.service import DEFAULT_LIMIT, MAX_LIMIT, InvoiceService
from app.schemas.common import Page
from app.schemas.invoice import InvoiceCreate, InvoiceOut, InvoicePatch, InvoiceSummaryOut
from app.security.dependencies import CurrentUserContext, DbSession, OwnerContext

router = APIRouter(prefix="/api/invoices", tags=["invoices"])


@router.get("", response_model=Page[InvoiceOut])
def list_invoices(
    ctx: CurrentUserContext,
    db: DbSession,
    status_filter: Annotated[str | None, Query(alias="status", max_length=20)] = None,
    client_id: uuid.UUID | None = None,
    q: Annotated[str | None, Query(max_length=200)] = None,
    cursor: Annotated[str | None, Query(max_length=512)] = None,
    limit: Annotated[int, Query(ge=1, le=MAX_LIMIT)] = DEFAULT_LIMIT,
) -> Page[InvoiceOut]:
    items, next_cursor = InvoiceService(db, ctx.workspace_id).list(
        status=status_filter,
        client_id=client_id,
        q=q,
        cursor=cursor,
        limit=limit,
    )
    return Page[InvoiceOut](items=items, next_cursor=next_cursor)


@router.get("/summary", response_model=InvoiceSummaryOut)
def invoice_summary(ctx: CurrentUserContext, db: DbSession) -> InvoiceSummaryOut:
    return InvoiceService(db, ctx.workspace_id).summary()


@router.post("", status_code=status.HTTP_201_CREATED, response_model=InvoiceOut)
def create_invoice(
    payload: InvoiceCreate, request: Request, db: DbSession, ctx: OwnerContext
) -> InvoiceOut:
    return InvoiceService(db, ctx.workspace_id).create(
        payload, actor_id=ctx.user.id, ip=client_ip(request)
    )


@router.get("/{invoice_id}", response_model=InvoiceOut)
def get_invoice(invoice_id: uuid.UUID, ctx: CurrentUserContext, db: DbSession) -> InvoiceOut:
    return InvoiceService(db, ctx.workspace_id).get(invoice_id)


@router.patch("/{invoice_id}", response_model=InvoiceOut)
def patch_invoice(
    invoice_id: uuid.UUID, payload: InvoicePatch, request: Request, db: DbSession, ctx: OwnerContext
) -> InvoiceOut:
    return InvoiceService(db, ctx.workspace_id).update(
        invoice_id, payload, actor_id=ctx.user.id, ip=client_ip(request)
    )


@router.delete("/{invoice_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_invoice(
    invoice_id: uuid.UUID, request: Request, db: DbSession, ctx: OwnerContext
) -> Response:
    InvoiceService(db, ctx.workspace_id).delete(
        invoice_id, actor_id=ctx.user.id, ip=client_ip(request)
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{invoice_id}/send", response_model=InvoiceOut)
def send_invoice(
    invoice_id: uuid.UUID, request: Request, db: DbSession, ctx: OwnerContext
) -> InvoiceOut:
    return InvoiceService(db, ctx.workspace_id).send(
        invoice_id, actor_id=ctx.user.id, ip=client_ip(request)
    )


@router.post("/{invoice_id}/mark-paid", response_model=InvoiceOut)
def mark_invoice_paid(
    invoice_id: uuid.UUID, request: Request, db: DbSession, ctx: OwnerContext
) -> InvoiceOut:
    return InvoiceService(db, ctx.workspace_id).mark_paid(
        invoice_id, actor_id=ctx.user.id, ip=client_ip(request)
    )


@router.post("/{invoice_id}/mark-overdue", response_model=InvoiceOut)
def mark_invoice_overdue(
    invoice_id: uuid.UUID, request: Request, db: DbSession, ctx: OwnerContext
) -> InvoiceOut:
    return InvoiceService(db, ctx.workspace_id).mark_overdue(
        invoice_id, actor_id=ctx.user.id, ip=client_ip(request)
    )


@router.post("/{invoice_id}/cancel", response_model=InvoiceOut)
def cancel_invoice(
    invoice_id: uuid.UUID, request: Request, db: DbSession, ctx: OwnerContext
) -> InvoiceOut:
    return InvoiceService(db, ctx.workspace_id).cancel(
        invoice_id, actor_id=ctx.user.id, ip=client_ip(request)
    )


@router.get("/{invoice_id}/pdf")
def download_invoice_pdf(invoice_id: uuid.UUID, ctx: CurrentUserContext, db: DbSession) -> Response:
    pdf_bytes, filename = InvoiceService(db, ctx.workspace_id).render_pdf(invoice_id)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
