"""RBAC exists structurally in Phase 1, even though the accountant invite flow is Phase 5.

These tests insert an accountant membership directly, then prove the read-only guarantee end to end:
the middleware (deny-by-default on writes) and the require_owner dependency must both hold.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from tests.conftest import auth_headers, register


def _make_accountant(client, owner: dict, db_sessionmaker) -> dict[str, str]:
    from app.models import User, WorkspaceMember, WorkspaceRole
    from app.security.tokens import generate_opaque_token, hash_opaque_token
    from app.db import SessionLocal  # noqa: F401  (kept for clarity of the seam)

    email = f"accountant-{uuid.uuid4().hex[:8]}@example.com"
    password = "accountant-password"
    client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": password,
            "full_name": "Accountant",
            "business_name": "Accountant's own workspace",
            "base_currency": "EUR",
        },
    )

    with db_sessionmaker() as db:
        user = db.query(User).filter(User.email == email).one()
        # Replace the self-created owner membership with an accountant membership on the owner's ws.
        db.query(WorkspaceMember).filter(WorkspaceMember.user_id == user.id).delete()
        db.add(
            WorkspaceMember(
                workspace_id=uuid.UUID(owner["workspace"]["id"]),
                user_id=user.id,
                role=WorkspaceRole.ACCOUNTANT,
                invited_by=uuid.UUID(owner["user"]["id"]),
                invited_at=datetime.now(timezone.utc),
                created_at=datetime.now(timezone.utc),
            )
        )
        db.commit()

    login = client.post("/api/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200, login.text
    return auth_headers(login.json()["access_token"])


def test_accountant_can_read_but_not_write(client, owner, db_sessionmaker, a_client):
    headers = _make_accountant(client, owner, db_sessionmaker)

    assert client.get("/api/auth/me", headers=headers).json()["role"] == "accountant"
    assert client.get("/api/workspace", headers=headers).status_code == 200
    assert client.get("/api/clients", headers=headers).status_code == 200
    assert client.get(f"/api/clients/{a_client['id']}", headers=headers).status_code == 200

    create = client.post("/api/clients", json={"name": "Sneaky"}, headers=headers)
    assert create.status_code == 403
    assert create.json()["error"]["code"] == "read_only_role"

    assert (
        client.patch(f"/api/clients/{a_client['id']}", json={"name": "x"}, headers=headers).status_code
        == 403
    )
    assert client.delete(f"/api/clients/{a_client['id']}", headers=headers).status_code == 403
    assert client.patch("/api/workspace", json={"city": "x"}, headers=headers).status_code == 403


def test_accountant_cannot_see_deleted_clients(client, owner, db_sessionmaker, a_client):
    headers = _make_accountant(client, owner, db_sessionmaker)

    response = client.get("/api/clients?include_deleted=true", headers=headers)
    assert response.status_code == 403


def test_revoked_membership_invalidates_access_token(client, owner, db_sessionmaker):
    headers = _make_accountant(client, owner, db_sessionmaker)

    with db_sessionmaker() as db:
        from app.models import WorkspaceMember

        db.query(WorkspaceMember).filter(
            WorkspaceMember.workspace_id == uuid.UUID(owner["workspace"]["id"])
        ).filter(WorkspaceMember.role == "accountant").delete()
        db.commit()

    response = client.get("/api/clients", headers=headers)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_token"
