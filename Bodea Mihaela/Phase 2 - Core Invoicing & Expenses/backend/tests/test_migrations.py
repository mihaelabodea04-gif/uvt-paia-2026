"""Schema is built by the Alembic migration (not by metadata) so ORM/migration drift is caught.

This is the test that would have caught enums being persisted by *name* (`OWNER`) while the
migration's CHECK constraint expects the *value* (`owner`) — a bug SQLite metadata-only tests miss
because `create_all` renders no CHECK constraint at all.
"""
from __future__ import annotations

import uuid
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker

from app.config import Settings
from app.db import get_db
from app.main import create_app

BACKEND_DIR = Path(__file__).resolve().parents[1]
EXPECTED_TABLES = {
    "users",
    "workspaces",
    "workspace_members",
    "clients",
    "auth_tokens",
    "audit_logs",
    "invoice_sequences",
    "invoices",
    "invoice_items",
    "expenses",
    "alembic_version",
}


@pytest.fixture()
def migrated_db(tmp_path):
    db_path = tmp_path / "migrated.db"
    url = f"sqlite+pysqlite:///{db_path.as_posix()}"

    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")

    engine = create_engine(url)
    yield engine, config
    engine.dispose()


def test_migration_creates_expected_schema(migrated_db):
    engine, _ = migrated_db
    tables = set(inspect(engine).get_table_names())
    assert EXPECTED_TABLES <= tables


def test_migration_roundtrip_downgrade_and_upgrade(migrated_db):
    engine, config = migrated_db

    command.downgrade(config, "base")
    assert "users" not in inspect(engine).get_table_names()

    command.upgrade(config, "head")
    assert "users" in inspect(engine).get_table_names()


def test_api_works_against_migrated_schema(migrated_db):
    engine, _ = migrated_db
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    settings = Settings(
        env="test",
        jwt_secret="test-secret-that-is-long-enough-for-hs256-0123456789",
        argon2_time_cost=1,
        argon2_memory_cost=8192,
        database_url=str(engine.url),
    )
    app = create_app(settings)

    def _override_get_db():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db

    with TestClient(app) as client:
        register = client.post(
            "/api/auth/register",
            json={
                "email": f"migrated-{uuid.uuid4().hex[:6]}@example.com",
                "password": "migrated-schema-password",
                "full_name": "Migrated User",
                "business_name": "Migrated Studio",
                "base_currency": "EUR",
            },
        )
        assert register.status_code == 201, register.text

        headers = {"Authorization": f"Bearer {register.json()['access_token']}"}
        created = client.post("/api/clients", json={"name": "Migrated Client"}, headers=headers)
        assert created.status_code == 201, created.text

    # The enum columns must hold the enum *values*, matching the CHECK constraints.
    with engine.connect() as connection:
        roles = [row[0] for row in connection.execute(text("SELECT role FROM workspace_members"))]
        statuses = [row[0] for row in connection.execute(text("SELECT status FROM clients"))]
    assert roles == ["owner"]
    assert statuses == ["active"]
