"""Print the live PostgreSQL schema (tables, columns, constraints, indexes) for verification."""
from __future__ import annotations

import os
import sys

import psycopg

DSN = os.environ.get(
    "DATABASE_URL", "postgresql+psycopg://ledger:ledger@127.0.0.1:5544/ledger"
).replace("postgresql+psycopg://", "postgresql://")


def main() -> int:
    with psycopg.connect(DSN) as conn:
        print("== server ==")
        print(conn.execute("SELECT version()").fetchone()[0])

        print("\n== tables ==")
        for (name,) in conn.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY tablename"
        ):
            print(f"  {name}")

        print("\n== constraints ==")
        for table, conname, definition in conn.execute(
            """
            SELECT rel.relname, con.conname, pg_get_constraintdef(con.oid)
            FROM pg_constraint con
            JOIN pg_class rel ON rel.oid = con.conrelid
            JOIN pg_namespace ns ON ns.oid = rel.relnamespace
            WHERE ns.nspname = 'public'
            ORDER BY rel.relname, con.conname
            """
        ):
            print(f"  {table}.{conname}: {definition}")

        print("\n== indexes ==")
        for tablename, indexname, definition in conn.execute(
            """
            SELECT tablename, indexname, indexdef FROM pg_indexes
            WHERE schemaname = 'public' ORDER BY tablename, indexname
            """
        ):
            print(f"  {tablename}.{indexname}")
            print(f"      {definition}")

        print("\n== numeric columns (money must never be float) ==")
        for table, column, data_type, precision, scale in conn.execute(
            """
            SELECT table_name, column_name, data_type, numeric_precision, numeric_scale
            FROM information_schema.columns
            WHERE table_schema = 'public' AND data_type IN ('numeric', 'real', 'double precision')
            ORDER BY table_name, column_name
            """
        ):
            print(f"  {table}.{column}: {data_type}({precision},{scale})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
