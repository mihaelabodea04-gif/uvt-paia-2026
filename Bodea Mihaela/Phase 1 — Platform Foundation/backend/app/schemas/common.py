from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field, field_validator

T = TypeVar("T")


# --------------------------------------------------------------------------- #
# Shared primitives
# --------------------------------------------------------------------------- #

CURRENCY_RE = re.compile(r"^[A-Z]{3}$")
COUNTRY_RE = re.compile(r"^[A-Z]{2}$")


def normalise_email(value: str) -> str:
    return value.strip().lower()


def normalise_currency(value: str | None) -> str | None:
    if value is None:
        return None
    return value.strip().upper()


def normalise_country(value: str | None) -> str | None:
    if value is None:
        return None
    return value.strip().upper() or None


def normalise_tax_id(value: str | None) -> str | None:
    """Strip separators and upper-case; country-specific validation is a later provider concern."""
    if value is None:
        return None
    cleaned = re.sub(r"[\s.\-]", "", value).upper()
    return cleaned or None


class BaseSchema(BaseModel):
    """Reject unknown fields: a typo in a PATCH must fail loudly instead of being silently ignored."""

    model_config = ConfigDict(extra="forbid", from_attributes=True)


class Page(BaseModel, Generic[T]):
    items: list[T]
    next_cursor: str | None = None


class ErrorDetail(BaseModel):
    field: str
    message: str


class ErrorBody(BaseModel):
    code: str
    message: str
    details: list[ErrorDetail] = Field(default_factory=list)


class ErrorResponse(BaseModel):
    error: ErrorBody


# --------------------------------------------------------------------------- #
# Merge patch (RFC 7396)
# --------------------------------------------------------------------------- #


def unset_fields(payload: dict[str, Any]) -> set[str]:
    """Fields present with a non-null value - the only ones that can change on a merge patch."""
    return {key for key, value in payload.items() if value is not None}


def cleared_fields(payload: dict[str, Any]) -> set[str]:
    """Fields explicitly sent as null in a merge patch (meaning: clear the column)."""
    return {key for key, value in payload.items() if value is None}


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid.uuid4())


def encode_cursor(client_id: uuid.UUID) -> str:
    return json.dumps({"id": str(client_id)}, separators=(",", ":"))


def decode_cursor(cursor: str) -> uuid.UUID:
    try:
        payload = json.loads(cursor)
        return uuid.UUID(payload["id"])
    except (ValueError, KeyError, TypeError) as exc:
        from app.errors import ApiError

        raise ApiError(422, "invalid_cursor", "Cursor is not valid.") from exc
