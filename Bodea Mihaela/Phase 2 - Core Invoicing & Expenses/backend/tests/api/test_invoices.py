from __future__ import annotations

import uuid
from datetime import date, timedelta

from tests.conftest import auth_headers, register


def _create_client(client, headers, **overrides) -> dict:
    payload = {
        "name": "Nordwind GmbH",
        "email": "billing@nordwind.de",
        "default_currency": "EUR",
        "payment_terms_days": 14,
        **overrides,
    }
    res = client.post("/api/clients", json=payload, headers=headers)
    assert res.status_code == 201, res.text
    return res.json()


def test_create_invoice_derives_defaults_and_computes_totals(client, owner_headers):
    c = _create_client(client, owner_headers, default_currency="RON", payment_terms_days=30)
    issue = date(2026, 12, 1)

    res = client.post(
        "/api/invoices",
        json={
            "client_id": c["id"],
            "issue_date": issue.isoformat(),
            "discount_type": "percent",
            "discount_value": "10.00",
            "notes": "Net 30",
            "items": [
                {"description": "API design", "quantity": "10.00", "unit_price": "100.00", "tax_rate": "19.00"},
                {"description": "Support", "quantity": "2.00", "unit_price": "50.00", "tax_rate": "0.00"},
            ],
        },
        headers=owner_headers,
    )
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["invoice_number"] == "INV-2026-0001"
    assert body["status"] == "draft"
    assert body["currency"] == "RON"
    assert body["due_date"] == (issue + timedelta(days=30)).isoformat()
    assert body["subtotal"] == "1100.00"
    assert body["discount_total"] == "110.00"
    # 19% on 1000.00 = 190.00; scaled by 0.9 = 171.00
    assert body["tax_total"] == "171.00"
    assert body["total"] == "1161.00"
    assert body["base_currency_total"] is None  # EUR workspace, RON invoice
    assert len(body["items"]) == 2


def test_invoice_numbers_auto_increment_per_workspace(client, owner_headers):
    c = _create_client(client, owner_headers)
    first = client.post(
        "/api/invoices",
        json={
            "client_id": c["id"],
            "issue_date": "2026-12-01",
            "items": [{"description": "Work A", "quantity": "1", "unit_price": "100", "tax_rate": "0"}],
        },
        headers=owner_headers,
    ).json()
    second = client.post(
        "/api/invoices",
        json={
            "client_id": c["id"],
            "issue_date": "2026-12-02",
            "items": [{"description": "Work B", "quantity": "1", "unit_price": "200", "tax_rate": "0"}],
        },
        headers=owner_headers,
    ).json()

    assert first["invoice_number"] == "INV-2026-0001"
    assert second["invoice_number"] == "INV-2026-0002"
    assert second["base_currency_total"] == "200.00"


def test_invoice_lifecycle_transitions_and_edit_locks(client, owner_headers):
    c = _create_client(client, owner_headers)
    inv = client.post(
        "/api/invoices",
        json={
            "client_id": c["id"],
            "issue_date": "2026-12-01",
            "due_date": "2026-12-15",
            "items": [{"description": "Sprint 1", "quantity": "5", "unit_price": "100", "tax_rate": "19"}],
        },
        headers=owner_headers,
    ).json()
    inv_id = inv["id"]

    # Draft can be patched
    patched = client.patch(
        f"/api/invoices/{inv_id}",
        json={"notes": "Updated note", "items": [{"description": "Sprint 1+", "quantity": "6", "unit_price": "100", "tax_rate": "19"}]},
        headers=owner_headers,
    )
    assert patched.status_code == 200
    assert patched.json()["subtotal"] == "600.00"
    assert patched.json()["total"] == "714.00"

    # Send -> Sent
    sent = client.post(f"/api/invoices/{inv_id}/send", headers=owner_headers)
    assert sent.status_code == 200
    assert sent.json()["status"] == "sent"
    assert sent.json()["sent_at"] is not None

    # Sent cannot be patched or deleted
    assert client.patch(f"/api/invoices/{inv_id}", json={"notes": "nope"}, headers=owner_headers).status_code == 409
    assert client.delete(f"/api/invoices/{inv_id}", headers=owner_headers).status_code == 409
    # Cannot send twice
    assert client.post(f"/api/invoices/{inv_id}/send", headers=owner_headers).status_code == 409

    # Sent -> Overdue -> Paid
    overdue = client.post(f"/api/invoices/{inv_id}/mark-overdue", headers=owner_headers)
    assert overdue.status_code == 200
    assert overdue.json()["status"] == "overdue"

    paid = client.post(f"/api/invoices/{inv_id}/mark-paid", headers=owner_headers)
    assert paid.status_code == 200
    assert paid.json()["status"] == "paid"
    assert paid.json()["paid_at"] is not None

    # Paid cannot be cancelled
    assert client.post(f"/api/invoices/{inv_id}/cancel", headers=owner_headers).status_code == 409


def test_draft_invoice_can_be_deleted_and_cancelled(client, owner_headers):
    c = _create_client(client, owner_headers)
    inv_del = client.post(
        "/api/invoices",
        json={"client_id": c["id"], "items": [{"description": "A", "quantity": "1", "unit_price": "50"}]},
        headers=owner_headers,
    ).json()
    assert client.delete(f"/api/invoices/{inv_del['id']}", headers=owner_headers).status_code == 204
    assert client.get(f"/api/invoices/{inv_del['id']}", headers=owner_headers).status_code == 404

    inv_cancel = client.post(
        "/api/invoices",
        json={"client_id": c["id"], "items": [{"description": "B", "quantity": "1", "unit_price": "50"}]},
        headers=owner_headers,
    ).json()
    cancelled = client.post(f"/api/invoices/{inv_cancel['id']}/cancel", headers=owner_headers)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert client.post(f"/api/invoices/{inv_cancel['id']}/mark-paid", headers=owner_headers).status_code == 409


def test_pdf_export_returns_valid_pdf(client, owner_headers):
    c = _create_client(client, owner_headers, name="Timișoara Tech SRL")
    inv = client.post(
        "/api/invoices",
        json={
            "client_id": c["id"],
            "notes": "Thank you for partnering with us.",
            "items": [{"description": "Backend development", "quantity": "12", "unit_price": "90", "tax_rate": "19"}],
        },
        headers=owner_headers,
    ).json()

    pdf = client.get(f"/api/invoices/{inv['id']}/pdf", headers=owner_headers)
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert inv["invoice_number"] in pdf.headers["content-disposition"]
    assert pdf.content.startswith(b"%PDF-")
    assert len(pdf.content) > 500


def test_client_delete_and_workspace_currency_locked_when_invoices_exist(client, owner_headers):
    c = _create_client(client, owner_headers)
    client.post(
        "/api/invoices",
        json={"client_id": c["id"], "items": [{"description": "Item", "quantity": "1", "unit_price": "10"}]},
        headers=owner_headers,
    )

    del_res = client.delete(f"/api/clients/{c['id']}", headers=owner_headers)
    assert del_res.status_code == 409
    assert del_res.json()["error"]["code"] == "client_has_invoices"

    ws_res = client.patch("/api/workspace", json={"base_currency": "USD"}, headers=owner_headers)
    assert ws_res.status_code == 409
    assert ws_res.json()["error"]["code"] == "base_currency_locked"


def test_invoices_isolated_between_workspaces_and_summary(client):
    alice = register(client)
    bob = register(client, email="bob@example.com", business_name="Bob Studio")
    alice_h = auth_headers(alice["access_token"])
    bob_h = auth_headers(bob["access_token"])

    c_alice = _create_client(client, alice_h)
    inv_alice = client.post(
        "/api/invoices",
        json={"client_id": c_alice["id"], "items": [{"description": "X", "quantity": "2", "unit_price": "100"}]},
        headers=alice_h,
    ).json()

    assert client.get(f"/api/invoices/{inv_alice['id']}", headers=bob_h).status_code == 404
    assert client.get(f"/api/invoices/{inv_alice['id']}/pdf", headers=bob_h).status_code == 404
    assert client.post(f"/api/invoices/{inv_alice['id']}/send", headers=bob_h).status_code == 404

    client.post(f"/api/invoices/{inv_alice['id']}/send", headers=alice_h)
    summary = client.get("/api/invoices/summary", headers=alice_h).json()
    assert summary["total_count"] == 1
    assert summary["sent_count"] == 1
    assert summary["outstanding_base_total"] == "200.00"


def test_accountant_can_read_invoices_and_pdf_but_cannot_write(client, owner, owner_headers, db_sessionmaker):
    from datetime import datetime, timezone
    from app.models import User, WorkspaceMember, WorkspaceRole

    c = _create_client(client, owner_headers)
    inv = client.post(
        "/api/invoices",
        json={"client_id": c["id"], "items": [{"description": "Audit", "quantity": "1", "unit_price": "100"}]},
        headers=owner_headers,
    ).json()

    email = f"acct-{uuid.uuid4().hex[:6]}@example.com"
    client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": "acct-password-123",
            "full_name": "Accountant",
            "business_name": "Acct",
            "base_currency": "EUR",
        },
    )
    with db_sessionmaker() as db:
        user = db.query(User).filter(User.email == email).one()
        db.query(WorkspaceMember).filter(WorkspaceMember.user_id == user.id).delete()
        db.add(
            WorkspaceMember(
                workspace_id=uuid.UUID(owner["workspace"]["id"]),
                user_id=user.id,
                role=WorkspaceRole.ACCOUNTANT,
                created_at=datetime.now(timezone.utc),
            )
        )
        db.commit()

    acct_h = auth_headers(
        client.post("/api/auth/login", json={"email": email, "password": "acct-password-123"}).json()["access_token"]
    )
    assert client.get("/api/invoices", headers=acct_h).status_code == 200
    assert client.get(f"/api/invoices/{inv['id']}", headers=acct_h).status_code == 200
    assert client.get(f"/api/invoices/{inv['id']}/pdf", headers=acct_h).status_code == 200
    assert client.post("/api/invoices", json={"client_id": c["id"], "items": [{"description": "X", "quantity": "1", "unit_price": "1"}]}, headers=acct_h).status_code == 403
    assert client.post(f"/api/invoices/{inv['id']}/send", headers=acct_h).status_code == 403
