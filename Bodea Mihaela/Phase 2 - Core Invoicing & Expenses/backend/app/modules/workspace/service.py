from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models import AuditLog, Invoice, Workspace, WorkspaceRole
from app.schemas.common import cleared_fields, unset_fields
from app.schemas.workspace import WorkspaceOut, WorkspacePatch

# Columns that may never be cleared with a null in a merge patch.
NOT_NULLABLE = {"business_name", "base_currency", "fiscal_year_start_month", "fiscal_year_start_day"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


class WorkspaceService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, workspace_id: uuid.UUID, role: WorkspaceRole) -> WorkspaceOut:
        workspace = self.db.get(Workspace, workspace_id)
        if workspace is None:
            # Only reachable if a workspace was deleted under a live token.
            raise ApiError(404, "workspace_not_found", "Workspace not found.")
        return _to_out(workspace, role)

    def update(
        self,
        *,
        workspace_id: uuid.UUID,
        actor_id: uuid.UUID,
        role: WorkspaceRole,
        patch: WorkspacePatch,
        ip: str | None = None,
    ) -> WorkspaceOut:
        workspace = self.db.get(Workspace, workspace_id)
        if workspace is None:
            raise ApiError(404, "workspace_not_found", "Workspace not found.")

        payload = patch.model_dump(exclude_unset=True)
        changed: dict[str, object] = {}

        for field in unset_fields(payload):
            new_value = payload[field]
            if getattr(workspace, field) != new_value:
                if field == "base_currency":
                    has_invoice = self.db.scalar(
                        select(Invoice.id).where(Invoice.workspace_id == workspace_id).limit(1)
                    )
                    if has_invoice is not None:
                        raise ApiError(
                            409,
                            "base_currency_locked",
                            "Reporting currency cannot be changed once invoices exist.",
                        )
                setattr(workspace, field, new_value)
                changed[field] = new_value

        for field in cleared_fields(payload):
            if field in NOT_NULLABLE:
                continue  # already rejected by the schema; belt and braces
            if getattr(workspace, field) is not None:
                setattr(workspace, field, None)
                changed[field] = None

        if not changed:
            return _to_out(workspace, role)

        workspace.updated_at = _now()
        self.db.add(
            AuditLog(
                workspace_id=workspace.id,
                actor_user_id=actor_id,
                action="workspace.updated",
                entity_type="workspace",
                entity_id=workspace.id,
                details=_json(changed),
                ip_address=ip,
                created_at=_now(),
            )
        )
        self.db.commit()
        self.db.refresh(workspace)
        return _to_out(workspace, role)


def _json(value: dict) -> str:
    import json

    return json.dumps(value, default=str)


def _to_out(workspace: Workspace, role: WorkspaceRole) -> WorkspaceOut:
    return WorkspaceOut(
        id=str(workspace.id),
        business_name=workspace.business_name,
        legal_name=workspace.legal_name,
        tax_id=workspace.tax_id,
        address_line1=workspace.address_line1,
        address_line2=workspace.address_line2,
        city=workspace.city,
        postal_code=workspace.postal_code,
        country_code=workspace.country_code,
        base_currency=workspace.base_currency,
        fiscal_year_start_month=workspace.fiscal_year_start_month,
        fiscal_year_start_day=workspace.fiscal_year_start_day,
        iban=workspace.iban,
        bank_name=workspace.bank_name,
        logo_url=workspace.logo_url,
        role=role.value,
    )
