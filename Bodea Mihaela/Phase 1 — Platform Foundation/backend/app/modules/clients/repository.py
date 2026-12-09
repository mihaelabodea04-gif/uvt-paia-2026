from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import Client, ClientStatus, Workspace


class ClientRepository:
    """Tenant scoping lives here, not in handlers: every query is filtered by workspace_id."""

    def __init__(self, db: Session, workspace_id: uuid.UUID) -> None:
        self.db = db
        self.workspace_id = workspace_id

    def get(self, client_id: uuid.UUID, *, include_deleted: bool = False) -> Client | None:
        stmt = select(Client).where(Client.id == client_id, Client.workspace_id == self.workspace_id)
        if not include_deleted:
            stmt = stmt.where(Client.deleted_at.is_(None))
        return self.db.scalar(stmt)

    def list_page(
        self,
        *,
        search: str | None,
        include_deleted: bool,
        after: tuple[datetime, uuid.UUID] | None,
        limit: int,
    ) -> list[Client]:
        """Keyset pagination on (created_at, id): stable while rows are inserted underneath."""
        stmt = select(Client).where(Client.workspace_id == self.workspace_id)
        if not include_deleted:
            stmt = stmt.where(Client.deleted_at.is_(None))
        if search:
            pattern = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    Client.name.ilike(pattern),
                    Client.email.ilike(pattern),
                    Client.tax_id.ilike(pattern),
                )
            )
        if after is not None:
            after_created, after_id = after
            stmt = stmt.where(
                or_(
                    Client.created_at > after_created,
                    (Client.created_at == after_created) & (Client.id > after_id),
                )
            )
        stmt = stmt.order_by(Client.created_at.asc(), Client.id.asc()).limit(limit)
        return list(self.db.scalars(stmt).all())

    def base_currency(self) -> str:
        value = self.db.scalar(select(Workspace.base_currency).where(Workspace.id == self.workspace_id))
        return value or "EUR"

    def add(self, client: Client) -> None:
        self.db.add(client)

    def soft_delete(self, client: Client, *, at: datetime) -> None:
        client.deleted_at = at
        client.status = ClientStatus.ARCHIVED
