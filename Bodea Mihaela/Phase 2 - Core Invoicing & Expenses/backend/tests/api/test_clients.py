from __future__ import annotations

from tests.conftest import CLIENT_PAYLOAD, auth_headers, register


def test_create_client_normalises_and_resolves_effective_currency(client, owner_headers):
    response = client.post("/api/clients", json=CLIENT_PAYLOAD, headers=owner_headers)

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Acme Consulting SRL"
    assert body["email"] == "billing@acme.example"
    assert body["tax_id"] == "RO123456789"
    assert body["country_code"] == "RO"
    assert body["default_currency"] == "RON"
    assert body["effective_currency"] == "RON"
    assert body["status"] == "active"
    assert body["is_deleted"] is False


def test_effective_currency_falls_back_to_workspace_base(client, owner_headers):
    created = client.post(
        "/api/clients", json={"name": "No Currency Ltd"}, headers=owner_headers
    ).json()

    assert created["default_currency"] is None
    assert created["effective_currency"] == "EUR"  # workspace base from registration


def test_get_patch_delete_roundtrip(client, owner_headers, a_client):
    client_id = a_client["id"]

    patched = client.patch(
        f"/api/clients/{client_id}",
        json={"payment_terms_days": 45, "notes": None, "city": "Sibiu"},
        headers=owner_headers,
    )
    assert patched.status_code == 200
    assert patched.json()["payment_terms_days"] == 45
    assert patched.json()["city"] == "Sibiu"
    assert patched.json()["notes"] is None

    assert client.delete(f"/api/clients/{client_id}", headers=owner_headers).status_code == 204
    assert client.get(f"/api/clients/{client_id}", headers=owner_headers).status_code == 404

    listed = client.get("/api/clients", headers=owner_headers).json()
    assert listed["items"] == []

    with_deleted = client.get(
        "/api/clients?include_deleted=true", headers=owner_headers
    ).json()
    assert [item["id"] for item in with_deleted["items"]] == [client_id]
    assert with_deleted["items"][0]["is_deleted"] is True
    assert with_deleted["items"][0]["status"] == "archived"


def test_patch_rejects_unknown_and_null_required_fields(client, owner_headers, a_client):
    client_id = a_client["id"]

    assert (
        client.patch(f"/api/clients/{client_id}", json={"nmae": "typo"}, headers=owner_headers).status_code
        == 422
    )
    assert (
        client.patch(f"/api/clients/{client_id}", json={"name": None}, headers=owner_headers).status_code
        == 422
    )
    assert (
        client.patch(
            f"/api/clients/{client_id}", json={"default_currency": "EU"}, headers=owner_headers
        ).status_code
        == 422
    )


def test_search_and_keyset_pagination(client, owner_headers):
    created = []
    for index in range(7):
        created.append(
            client.post(
                "/api/clients",
                json={"name": f"Client {index}", "email": f"c{index}@example.com"},
                headers=owner_headers,
            ).json()
        )

    first_page = client.get("/api/clients?limit=3", headers=owner_headers).json()
    assert len(first_page["items"]) == 3
    assert first_page["next_cursor"]

    # Insert a row "under" the cursor: the next page must not duplicate or skip documents.
    client.post("/api/clients", json={"name": "Inserted meanwhile"}, headers=owner_headers)

    second_page = client.get(
        f"/api/clients?limit=3&cursor={first_page['next_cursor']}", headers=owner_headers
    ).json()
    seen = [item["id"] for item in first_page["items"] + second_page["items"]]
    assert len(seen) == len(set(seen))

    search = client.get("/api/clients?q=Client 5", headers=owner_headers).json()
    assert [item["name"] for item in search["items"]] == ["Client 5"]

    assert client.get("/api/clients?cursor=garbage", headers=owner_headers).status_code == 422


def test_clients_are_isolated_between_workspaces(client):
    alice = register(client)
    bob = register(client, email="bob@example.com", business_name="Bob Studio")

    alice_client = client.post(
        "/api/clients",
        json={"name": "Alice's Client"},
        headers=auth_headers(alice["access_token"]),
    ).json()

    bob_headers = auth_headers(bob["access_token"])
    bob_client_id = client.post(
        "/api/clients", json={"name": "Bob's Client"}, headers=bob_headers
    ).json()["id"]

    # Cross-tenant ids are indistinguishable from missing ones.
    assert client.get(f"/api/clients/{alice_client['id']}", headers=bob_headers).status_code == 404
    assert (
        client.patch(
            f"/api/clients/{alice_client['id']}", json={"name": "pwned"}, headers=bob_headers
        ).status_code
        == 404
    )
    assert client.delete(f"/api/clients/{alice_client['id']}", headers=bob_headers).status_code == 404

    bob_list = client.get("/api/clients", headers=bob_headers).json()
    assert [item["id"] for item in bob_list["items"]] == [bob_client_id]


def test_client_mutations_are_audited(client, owner_headers, a_client, db_sessionmaker):
    from sqlalchemy import select

    from app.models import AuditLog

    client.patch(f"/api/clients/{a_client['id']}", json={"city": "Oradea"}, headers=owner_headers)
    client.delete(f"/api/clients/{a_client['id']}", headers=owner_headers)

    with db_sessionmaker() as db:
        actions = [row.action for row in db.scalars(select(AuditLog)).all()]

    for expected in ("client.created", "client.updated", "client.deleted"):
        assert expected in actions


def test_clients_require_authentication(client):
    assert client.get("/api/clients").status_code == 401
