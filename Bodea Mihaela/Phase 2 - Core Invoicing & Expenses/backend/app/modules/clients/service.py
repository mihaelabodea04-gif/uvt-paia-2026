from __future__ import annotations

import base64
import binascii
import json
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models import AuditLog, Client, ClientStatus, Invoice, WorkspaceRole
from app.modules.clients.repository import ClientRepository
from app.schemas.client import ClientCreate, ClientOut, ClientPatch
from app.schemas.common import cleared_fields, unset_fields

MAX_LIMIT = 100
DEFAULT_LIMIT = 25
NOT_NULLABLE = {"name", "payment_terms_days"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: datetime) -> str:
    return (value if value.tzinfo else value.replace(tzinfo=timezone.utc)).isoformat()


def encode_cursor(client: Client) -> str:
    raw = json.dumps({"created_at": _iso(client.created_at), "id": str(client.id)})
    return base64.urlsafe_b64encode(raw.encode()).decode()


def decode_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
    try:
        payload = json.loads(base64.urlsafe_b64decode(cursor.encode()).decode())
        return datetime.fromisoformat(payload["created_at"]), uuid.UUID(payload["id"])
    except (binascii.Error, ValueError, KeyError, TypeError) as exc:
        raise ApiError(422, "invalid_cursor", "Cursor is not valid.") from exc


class ClientService:
    def __init__(self, db: Session, workspace_id: uuid.UUID) -> None:
        self.db = db
        self.workspace_id = workspace_id
        self.repo = ClientRepository(db, workspace_id)

    # ------------------------------------------------------------------ #
    # Read
    # ------------------------------------------------------------------ #

    def list(
        self,
        *,
        q: str | None,
        cursor: str | None,
        limit: int,
        include_deleted: bool,
        role: WorkspaceRole,
    ) -> tuple[list[ClientOut], str | None]:
        limit = max(1, min(limit, MAX_LIMIT))
        if include_deleted and role is not WorkspaceRole.OWNER:
            raise ApiError(403, "read_only_role", "Only the owner may inspect deleted clients.")

        after: tuple[datetime, uuid.UUID] | None = decode_cursor(cursor) if cursor else None
        # Fetch limit+1 to know whether a next page exists without a second query.
        rows = self.repo.list_page(
            search=q, include_deleted=include_deleted, after=after, limit=limit + 1
        )
        has_more = len(rows) > limit
        page = rows[:limit]
        next_cursor = encode_cursor(page[-1]) if has_more and page else None
        return [self._out(client) for client in page], next_cursor

    def get(self, client_id: uuid.UUID) -> ClientOut:
        client = self.repo.get(client_id)
        if client is None:
            # Cross-tenant ids are indistinguishable from missing ones: no existence leak.
            raise ApiError(404, "client_not_found", "Client not found.")
        return self._out(client)

    # ------------------------------------------------------------------ #
    # Write
    # ------------------------------------------------------------------ #

    def create(self, payload: ClientCreate, *, actor_id: uuid.UUID, ip: str | None) -> ClientOut:
        now = _now()
        client = Client(
            workspace_id=self.workspace_id,
            status=ClientStatus.ACTIVE,
            created_at=now,
            updated_at=now,
            **payload.model_dump(),
        )
        self.repo.add(client)
        self.db.flush()
        self._audit(actor_id=actor_id, action="client.created", client=client, ip=ip)
        self.db.commit()
        self.db.refresh(client)
        return self._out(client)

    def update(
        self, client_id: uuid.UUID, payload: ClientPatch, *, actor_id: uuid.UUID, ip: str | None
    ) -> ClientOut:
        client = self.repo.get(client_id)
        if client is None:
            raise ApiError(404, "client_not_found", "Client not found.")

        data = payload.model_dump(exclude_unset=True)
        changed: dict[str, object] = {}

        for field in unset_fields(data):
            if getattr(client, field) != data[field]:
                setattr(client, field, data[field])
                changed[field] = data[field]

        for field in cleared_fields(data):
            if field in NOT_NULLABLE:
                continue  # schema already rejects this; belt and braces
            if getattr(client, field) is not None:
                setattr(client, field, None)
                changed[field] = None

        if changed:
            client.updated_at = _now()
            self._audit(actor_id=actor_id, action="client.updated", client=client, ip=ip, details=changed)
            self.db.commit()
            self.db.refresh(client)
        return self._out(client)

    def delete(self, client_id: uuid.UUID, *, actor_id: uuid.UUID, ip: str | None) -> None:
        client = self.repo.get(client_id)
        if client is None:
            raise ApiError(404, "client_not_found", "Client not found.")
        has_invoice = self.db.scalar(
            select(Invoice.id).where(
                Invoice.workspace_id == self.workspace_id,
                Invoice.client_id == client_id,
            ).limit(1)
        )
        if has_invoice is not None:
            raise ApiError(
                409,
                "client_has_invoices",
                "Cannot delete a client that has existing invoices.",
            )
        self.repo.soft_delete(client, at=_now())
        client.updated_at = _now()
        self._audit(actor_id=actor_id, action="client.deleted", client=client, ip=ip)
        self.db.commit()

    # ------------------------------------------------------------------ #
    # Internals
    # ------------------------------------------------------------------ #

    def _audit(
        self,
        *,
        actor_id: uuid.UUID,
        action: str,
        client: Client,
        ip: str | None,
        details: dict | None = None,
    ) -> None:
        self.db.add(
            AuditLog(
                workspace_id=self.workspace_id,
                actor_user_id=actor_id,
                action=action,
                entity_type="client",
                entity_id=client.id,
                details=json.dumps(details, default=str) if details else None,
                ip_address=ip,
                created_at=_now(),
            )
        )

    def _out(self, client: Client) -> ClientOut:
        return ClientOut(
            id=str(client.id),
            name=client.name,
            email=client.email,
            tax_id=client.tax_id,
            contact_name=client.contact_name,
            phone=client.phone,
            address_line1=client.address_line1,
            address_line2=client.address_line2,
            city=client.city,
            postal_code=client.postal_code,
            country_code=client.country_code,
            default_currency=client.default_currency,
            effective_currency=client.default_currency or self.repo.base_currency(),
            payment_terms_days=client.payment_terms_days,
            notes=client.notes,
            status=client.status.value,
            is_deleted=client.deleted_at is not None,
            created_at=_iso(client.created_at),
            updated_at=_iso(client.updated_at),
        )
