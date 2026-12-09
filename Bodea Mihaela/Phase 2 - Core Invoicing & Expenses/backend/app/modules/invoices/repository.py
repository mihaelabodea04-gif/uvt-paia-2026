from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models import Client, Invoice, InvoiceSequence, InvoiceStatus, Workspace


class InvoiceRepository:
    """Tenant-scoped invoice persistence."""

    def __init__(self, db: Session, workspace_id: uuid.UUID) -> None:
        self.db = db
        self.workspace_id = workspace_id

    def get(self, invoice_id: uuid.UUID) -> Invoice | None:
        stmt = (
            select(Invoice)
            .options(joinedload(Invoice.client), selectinload(Invoice.items))
            .where(Invoice.id == invoice_id, Invoice.workspace_id == self.workspace_id)
        )
        return self.db.scalar(stmt)

    def get_client(self, client_id: uuid.UUID) -> Client | None:
        return self.db.scalar(
            select(Client).where(
                Client.id == client_id,
                Client.workspace_id == self.workspace_id,
                Client.deleted_at.is_(None),
            )
        )

    def get_workspace(self) -> Workspace:
        ws = self.db.get(Workspace, self.workspace_id)
        assert ws is not None
        return ws

    def next_invoice_number(self, year: int) -> str:
        """Atomically increment per-workspace yearly counter and format INV-YYYY-NNNN."""
        stmt = select(InvoiceSequence).where(
            InvoiceSequence.workspace_id == self.workspace_id,
            InvoiceSequence.year == year,
        )
        dialect = self.db.bind.dialect.name if self.db.bind is not None else "sqlite"
        if dialect != "sqlite":
            stmt = stmt.with_for_update()

        seq = self.db.scalar(stmt)
        if seq is None:
            seq = InvoiceSequence(workspace_id=self.workspace_id, year=year, last_number=1)
            self.db.add(seq)
            self.db.flush()
        else:
            seq.last_number += 1
            self.db.flush()
        return f"INV-{year}-{seq.last_number:04d}"

    def list_page(
        self,
        *,
        status: str | None,
        client_id: uuid.UUID | None,
        search: str | None,
        after: tuple[datetime, uuid.UUID] | None,
        limit: int,
        today: date,
    ) -> list[Invoice]:
        stmt = (
            select(Invoice)
            .join(Client, Invoice.client_id == Client.id)
            .options(joinedload(Invoice.client), selectinload(Invoice.items))
            .where(Invoice.workspace_id == self.workspace_id)
        )
        if status:
            if status == InvoiceStatus.OVERDUE.value:
                stmt = stmt.where(
                    or_(
                        Invoice.status == InvoiceStatus.OVERDUE,
                        and_(Invoice.status == InvoiceStatus.SENT, Invoice.due_date < today),
                    )
                )
            else:
                stmt = stmt.where(Invoice.status == InvoiceStatus(status))
        if client_id is not None:
            stmt = stmt.where(Invoice.client_id == client_id)
        if search:
            pattern = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    Invoice.invoice_number.ilike(pattern),
                    Client.name.ilike(pattern),
                )
            )
        if after is not None:
            after_created, after_id = after
            stmt = stmt.where(
                or_(
                    Invoice.created_at < after_created,
                    and_(Invoice.created_at == after_created, Invoice.id < after_id),
                )
            )
        stmt = stmt.order_by(Invoice.created_at.desc(), Invoice.id.desc()).limit(limit)
        return list(self.db.scalars(stmt).unique().all())

    def all_for_summary(self) -> list[Invoice]:
        stmt = select(Invoice).where(Invoice.workspace_id == self.workspace_id)
        return list(self.db.scalars(stmt).all())

    def add(self, invoice: Invoice) -> None:
        self.db.add(invoice)

    def delete(self, invoice: Invoice) -> None:
        self.db.delete(invoice)
