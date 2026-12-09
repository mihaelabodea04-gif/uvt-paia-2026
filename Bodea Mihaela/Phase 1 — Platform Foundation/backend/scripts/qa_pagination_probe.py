"""Probe pagination: does page 1 of 25 issue a next_cursor, and does page 2 advance?"""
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
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        total = 0
        cursor = None
        pages = 0
        while pages < 10:
            params = {"limit": 5}
            if cursor:
                params["cursor"] = cursor
            page = client.get("/clients", params=params, headers=headers)
            page.raise_for_status()
            body = page.json()
            pages += 1
            total += len(body["items"])
            print(f"page {pages}: {len(body['items'])} items, next_cursor={'yes' if body['next_cursor'] else 'no'}")
            cursor = body["next_cursor"]
            if not cursor:
                break

        print(f"paged total: {total} across {pages} page(s)")

        first = client.get("/clients", headers=headers).json()
        print(f"default limit page size: {len(first['items'])}, next_cursor={'yes' if first['next_cursor'] else 'no'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
