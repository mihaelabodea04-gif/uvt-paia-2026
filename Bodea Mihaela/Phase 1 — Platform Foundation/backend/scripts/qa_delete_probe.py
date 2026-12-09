"""Probe: after DELETE, is the client soft-deleted server-side and what does the list return?"""
from __future__ import annotations

import os
import sys

import httpx

BASE = os.environ.get("QA_BASE", "http://127.0.0.1:3000/api")


def main() -> int:
    with httpx.Client(base_url=BASE, timeout=20) as client:
        login = client.post(
            "/auth/login",
            json={"email": "demo@freelancer.example", "password": "demo-password-2026"},
        )
        login.raise_for_status()
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        created = client.post("/clients", json={"name": "Delete Probe"}, headers=headers)
        created.raise_for_status()
        client_id = created.json()["id"]
        print(f"created {client_id}")

        before = client.get("/clients", params={"q": "Delete Probe"}, headers=headers).json()
        print(f"list before delete: {len(before['items'])} item(s)")

        deleted = client.delete(f"/clients/{client_id}", headers=headers)
        print(f"delete status: {deleted.status_code}")

        after = client.get("/clients", params={"q": "Delete Probe"}, headers=headers).json()
        print(f"list after delete: {len(after['items'])} item(s)")
        if after["items"]:
            item = after["items"][0]
            print(f"  has is_deleted={item['is_deleted']} status={item['status']}")

        single = client.get(f"/clients/{client_id}", headers=headers)
        print(f"GET deleted client: {single.status_code}")
        with_deleted = client.get(
            "/clients", params={"q": "Delete Probe", "include_deleted": "true"}, headers=headers
        ).json()
        print(f"list include_deleted: {len(with_deleted['items'])} item(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
