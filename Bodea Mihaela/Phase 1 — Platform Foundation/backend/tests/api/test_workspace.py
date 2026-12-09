from __future__ import annotations

from tests.conftest import CLIENT_PAYLOAD, auth_headers, register


def test_get_workspace_returns_profile(client, owner_headers):
    response = client.get("/api/workspace", headers=owner_headers)

    assert response.status_code == 200
    body = response.json()
    assert body["business_name"] == "Bodea Studio"
    assert body["fiscal_year_start_month"] == 1
    assert body["fiscal_year_start_day"] == 1
    assert body["role"] == "owner"


def test_patch_workspace_merge_semantics(client, owner_headers):
    first = client.patch(
        "/api/workspace",
        json={"legal_name": "Bodea Studio SRL", "tax_id": "ro 12 34", "city": "Cluj-Napoca"},
        headers=owner_headers,
    )
    assert first.status_code == 200
    assert first.json()["tax_id"] == "RO1234"
    assert first.json()["legal_name"] == "Bodea Studio SRL"

    # Only the sent field changes...
    second = client.patch("/api/workspace", json={"city": None}, headers=owner_headers)
    assert second.status_code == 200
    body = second.json()
    assert body["city"] is None
    assert body["legal_name"] == "Bodea Studio SRL"
    assert body["business_name"] == "Bodea Studio"

    # ...and nothing else is touched when the patch is empty.
    third = client.patch("/api/workspace", json={}, headers=owner_headers)
    assert third.json() == body


def test_patch_workspace_rejects_invalid_values(client, owner_headers):
    assert (
        client.patch("/api/workspace", json={"iban": "nope"}, headers=owner_headers).status_code
        == 422
    )
    assert (
        client.patch(
            "/api/workspace", json={"fiscal_year_start_day": 30}, headers=owner_headers
        ).status_code
        == 422
    )
    assert (
        client.patch("/api/workspace", json={"unknown": 1}, headers=owner_headers).status_code
        == 422
    )


def test_workspace_update_is_audited(client, owner_headers, db_sessionmaker):
    from sqlalchemy import select

    from app.models import AuditLog

    client.patch("/api/workspace", json={"city": "Iași"}, headers=owner_headers)

    with db_sessionmaker() as db:
        actions = [row.action for row in db.scalars(select(AuditLog)).all()]
    assert "workspace.created" in actions
    assert "workspace.updated" in actions


def test_workspace_is_isolated_between_accounts(client):
    first = register(client)
    second = register(
        client, email="other@example.com", business_name="Other Studio", base_currency="USD"
    )

    # Login switches the "primary workspace" for a user; compare via their own tokens instead.
    a = client.get("/api/workspace", headers=auth_headers(first["access_token"])).json()
    b = client.get("/api/workspace", headers=auth_headers(second["access_token"])).json()

    assert a["id"] != b["id"]
    assert a["business_name"] == "Bodea Studio"
    assert b["business_name"] == "Other Studio"
    assert b["base_currency"] == "USD"
