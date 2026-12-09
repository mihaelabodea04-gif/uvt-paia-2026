"""Create the development database if it does not exist.

The portable PostgreSQL distribution shipped in .tools/ has server binaries only (no createdb),
so bootstrap goes through psycopg — the same driver the API uses.
"""
from __future__ import annotations

import os
import sys

import psycopg

HOST = os.environ.get("PGHOST", "127.0.0.1")
PORT = int(os.environ.get("PGPORT", "5544"))
USER = os.environ.get("PGUSER", "ledger")
PASSWORD = os.environ.get("PGPASSWORD", "ledger")
TARGET = os.environ.get("PGDATABASE", "ledger")


def main() -> int:
    with psycopg.connect(
        host=HOST, port=PORT, user=USER, password=PASSWORD, dbname="postgres", autocommit=True
    ) as conn:
        exists = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (TARGET,)).fetchone()
        if exists:
            print(f"database '{TARGET}' already exists")
            return 0
        conn.execute(f'CREATE DATABASE "{TARGET}"')
        print(f"created database '{TARGET}'")
    return 0


if __name__ == "__main__":
    sys.exit(main())
