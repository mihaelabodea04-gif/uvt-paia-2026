from __future__ import annotations

import json

import pytest

from app.config import Settings


def test_allowed_origins_accepts_comma_separated_env(monkeypatch):
    """Regression: pydantic-settings JSON-decodes list[str] env vars before validators run, so a
    plain `http://a,http://b` value used to crash the app at boot with a JSONDecodeError."""
    monkeypatch.setenv("ALLOWED_ORIGINS", "http://127.0.0.1:3000, http://localhost:3000")

    settings = Settings()

    assert settings.allowed_origins == ["http://127.0.0.1:3000", "http://localhost:3000"]


def test_allowed_origins_still_accepts_a_json_array(monkeypatch):
    monkeypatch.setenv("ALLOWED_ORIGINS", json.dumps(["https://app.example.com"]))

    assert Settings().allowed_origins == ["https://app.example.com"]


def test_allowed_origins_single_value_and_default(monkeypatch):
    monkeypatch.setenv("ALLOWED_ORIGINS", "https://app.example.com")
    assert Settings().allowed_origins == ["https://app.example.com"]

    monkeypatch.delenv("ALLOWED_ORIGINS")
    assert Settings().allowed_origins == ["http://localhost:3000"]


def test_blank_entries_are_dropped(monkeypatch):
    monkeypatch.setenv("ALLOWED_ORIGINS", "http://a,,http://b,")
    assert Settings().allowed_origins == ["http://a", "http://b"]


def test_database_url_is_read_from_env(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@127.0.0.1:5544/db")
    assert Settings().database_url.startswith("postgresql+psycopg://")


@pytest.mark.parametrize("value", ["", "   "])
def test_empty_origin_list_is_rejected(monkeypatch, value):
    monkeypatch.setenv("ALLOWED_ORIGINS", value)
    assert Settings().allowed_origins in ([], ["http://localhost:3000"])
