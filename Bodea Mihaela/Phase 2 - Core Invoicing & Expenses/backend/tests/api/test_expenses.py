from __future__ import annotations

import uuid

from tests.conftest import auth_headers, register


def test_create_list_filter_patch_and_delete_expense(client, owner_headers):
    res1 = client.post(
        "/api/expenses",
        json={
            "vendor": "JetBrains",
            "category": "Software",
            "expense_date": "2026-12-01",
            "amount": "200.00",
            "tax_amount": "38.00",
            "is_deductible": True,
            "notes": "IDE license",
        },
        headers=owner_headers,
    )
    assert res1.status_code == 201, res1.text
    e1 = res1.json()
    assert e1["currency"] == "EUR"
    assert e1["base_currency_amount"] == "200.00"
    assert e1["exchange_rate"] == "1.000000"

    res2 = client.post(
        "/api/expenses",
        json={
            "vendor": "Coffee Shop",
            "category": "Meals & Entertainment",
            "expense_date": "2026-12-05",
            "currency": "USD",
            "amount": "25.00",
            "tax_amount": "2.00",
            "is_deductible": False,
        },
        headers=owner_headers,
    )
    assert res2.status_code == 201
    assert res2.json()["base_currency_amount"] is None

    # Filter by category & deductible
    sw = client.get("/api/expenses?category=Software&is_deductible=true", headers=owner_headers).json()
    assert [item["id"] for item in sw["items"]] == [e1["id"]]

    # Search by vendor
    q_res = client.get("/api/expenses?q=Coffee", headers=owner_headers).json()
    assert len(q_res["items"]) == 1

    # Patch
    patched = client.patch(
        f"/api/expenses/{e1['id']}",
        json={"amount": "250.00", "notes": None},
        headers=owner_headers,
    )
    assert patched.status_code == 200
    assert patched.json()["amount"] == "250.00"
    assert patched.json()["base_currency_amount"] == "250.00"
    assert patched.json()["notes"] is None

    # Summary
    summary = client.get("/api/expenses/summary", headers=owner_headers).json()
    assert summary["total_count"] == 2
    assert summary["deductible_count"] == 1
    assert summary["deductible_base_amount"] == "250.00"

    # Delete
    assert client.delete(f"/api/expenses/{e1['id']}", headers=owner_headers).status_code == 204
    assert client.get(f"/api/expenses/{e1['id']}", headers=owner_headers).status_code == 404


def test_expense_rejects_tax_exceeding_amount(client, owner_headers):
    res = client.post(
        "/api/expenses",
        json={
            "vendor": "Bad Tax",
            "category": "Office & Supplies",
            "expense_date": "2026-12-01",
            "amount": "10.00",
            "tax_amount": "15.00",
        },
        headers=owner_headers,
    )
    assert res.status_code == 422


def test_expenses_isolated_between_workspaces(client):
    alice = register(client)
    bob = register(client, email="bob@example.com", business_name="Bob Studio")
    alice_h = auth_headers(alice["access_token"])
    bob_h = auth_headers(bob["access_token"])

    exp = client.post(
        "/api/expenses",
        json={
            "vendor": "Alice Tool",
            "category": "Software",
            "expense_date": "2026-12-01",
            "amount": "50.00",
        },
        headers=alice_h,
    ).json()

    assert client.get(f"/api/expenses/{exp['id']}", headers=bob_h).status_code == 404
    assert client.patch(f"/api/expenses/{exp['id']}", json={"vendor": "Hacked"}, headers=bob_h).status_code == 404
    assert client.delete(f"/api/expenses/{exp['id']}", headers=bob_h).status_code == 404


def test_expense_mutations_are_audited(client, owner_headers, db_sessionmaker):
    from sqlalchemy import select
    from app.models import AuditLog

    exp = client.post(
        "/api/expenses",
        json={
            "vendor": "Hetzner",
            "category": "Software",
            "expense_date": "2026-12-01",
            "amount": "30.00",
        },
        headers=owner_headers,
    ).json()
    client.patch(f"/api/expenses/{exp['id']}", json={"amount": "35.00"}, headers=owner_headers)
    client.delete(f"/api/expenses/{exp['id']}", headers=owner_headers)

    with db_sessionmaker() as db:
        actions = [row.action for row in db.scalars(select(AuditLog)).all()]
    for expected in ("expense.created", "expense.updated", "expense.deleted"):
        assert expected in actions
