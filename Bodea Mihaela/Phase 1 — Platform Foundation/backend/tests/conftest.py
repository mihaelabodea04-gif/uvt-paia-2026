from __future__ import annotations

import os
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import Settings
from app.db import Base, get_db
from app.main import create_app

# Tests run on SQLite by default (fast, no services). Point TEST_DATABASE_URL at PostgreSQL to run the
# very same suite against the real database — `pytest` then creates a throwaway schema per test, so the
# tests are isolated without dropping anything in a shared database.
TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")

# Lowest Argon2 cost keeps the suite fast; production defaults are untouched.
TEST_SETTINGS = dict(
    env="test",
    jwt_secret="test-secret-that-is-long-enough-for-hs256-0123456789",
    argon2_time_cost=1,
    argon2_memory_cost=8192,
    rate_limit_login_attempts=5,
)


@pytest.fixture()
def settings() -> Settings:
    return Settings(**TEST_SETTINGS, database_url=TEST_DATABASE_URL or "sqlite+pysqlite://")


def _postgres_schema_engine() -> tuple[object, str]:
    base_url = make_url(TEST_DATABASE_URL)
    schema = f"test_{uuid.uuid4().hex[:12]}"
    admin = create_engine(base_url, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    admin.dispose()

    engine = create_engine(
        base_url,
        connect_args={"options": f"-csearch_path={schema}"},
        pool_pre_ping=True,
    )
    return engine, schema


@pytest.fixture()
def db_sessionmaker():
    schema = None
    if TEST_DATABASE_URL:
        engine, schema = _postgres_schema_engine()
    else:
        engine = create_engine(
            "sqlite+pysqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )

        @event.listens_for(engine, "connect")
        def _fk_on(dbapi_connection, _):
            # Enforce foreign keys in SQLite so the tests catch the same integrity errors as PostgreSQL.
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    yield Session

    engine.dispose()
    if schema:
        admin = create_engine(make_url(TEST_DATABASE_URL), isolation_level="AUTOCOMMIT")
        with admin.connect() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()


@pytest.fixture()
def app(settings, db_sessionmaker):
    application = create_app(settings)

    def _override_get_db():
        db = db_sessionmaker()
        try:
            yield db
        finally:
            db.close()

    application.dependency_overrides[get_db] = _override_get_db
    return application


@pytest.fixture()
def client(app) -> TestClient:
    with TestClient(app) as test_client:
        yield test_client


REGISTER_PAYLOAD = {
    "email": "freelancer@example.com",
    "password": "correct-horse-battery",
    "full_name": "Mihaela Bodea",
    "business_name": "Bodea Studio",
    "base_currency": "EUR",
}


def register(client: TestClient, **overrides) -> dict:
    payload = {**REGISTER_PAYLOAD, **overrides}
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def owner(client) -> dict:
    return register(client)


@pytest.fixture()
def owner_headers(owner) -> dict[str, str]:
    return auth_headers(owner["access_token"])


CLIENT_PAYLOAD = {
    "name": "Acme Consulting SRL",
    "email": "billing@acme.example",
    "tax_id": "RO 123 456 789",
    "address_line1": "Str. Memorandumului 28",
    "city": "Cluj-Napoca",
    "country_code": "ro",
    "default_currency": "RON",
    "payment_terms_days": 30,
}


@pytest.fixture()
def a_client(client, owner_headers) -> dict:
    response = client.post("/api/clients", json=CLIENT_PAYLOAD, headers=owner_headers)
    assert response.status_code == 201, response.text
    return response.json()
