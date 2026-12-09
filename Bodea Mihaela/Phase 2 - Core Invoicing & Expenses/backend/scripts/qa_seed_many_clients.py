"""Create enough clients for the demo workspace to force multi-page UI pagination, then clean up.

Usage:
  python scripts/qa_seed_many_clients.py create 30
  python scripts/qa_seed_many_clients.py cleanup
"""
from __future__ import annotations

import os
import sys

import httpx

BASE = os.environ.get("QA_BASE", "http://127.0.0.1:3000/api")
PREFIX = "Pager QA"


def auth(client: httpx.Client) -> dict[str, str]:
    login = client.post(
        "/auth/login",
        json={"email": "demo@freelancer.example", "password": "demo-password-2026"},
    )
    login.raise_for_status()
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def create(count: int) -> int:
    with httpx.Client(base_url=BASE, timeout=30) as client:
        headers = auth(client)
        for index in range(count):
            response = client.post(
                "/clients", json={"name": f"{PREFIX} {index:03d}"}, headers=headers
            )
            response.raise_for_status()
        page = client.get("/clients", params={"limit": 100}, headers=headers).json()
        print(f"created {count}; workspace now has {len(page['items'])} visible clients")
    return 0


def cleanup() -> int:
    removed = 0
    with httpx.Client(base_url=BASE, timeout=30) as client:
        headers = auth(client)
        while True:
            page = client.get("/clients", params={"q": PREFIX, "limit": 100}, headers=headers).json()
            if not page["items"]:
                break
            for item in page["items"]:
                client.delete(f"/clients/{item['id']}", headers=headers).raise_for_status()
                removed += 1
    print(f"removed {removed} pager QA client(s)")
    return 0


if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else "create"
    if action == "cleanup":
        sys.exit(cleanup())
    sys.exit(create(int(sys.argv[2]) if len(sys.argv) > 2 else 30))
