from __future__ import annotations

import re
from typing import Annotated

from pydantic import StringConstraints, field_validator, model_validator

from app.schemas.common import (
    BaseSchema,
    CURRENCY_RE,
    COUNTRY_RE,
    normalise_country,
    normalise_currency,
    normalise_tax_id,
)

IBAN_RE = re.compile(r"^[A-Z]{2}[0-9A-Z]{13,32}$")


def _check_currency(value: str | None) -> str | None:
    if value is None:
        return None
    normalised = normalise_currency(value)
    if not normalised or not CURRENCY_RE.match(normalised):
        raise ValueError("must be a 3-letter ISO 4217 code")
    return normalised


def _check_country(value: str | None) -> str | None:
    if value is None:
        return None
    normalised = normalise_country(value)
    if not normalised or not COUNTRY_RE.match(normalised):
        raise ValueError("must be a 2-letter ISO 3166-1 code")
    return normalised


class WorkspaceOut(BaseSchema):
    id: str
    business_name: str
    legal_name: str | None
    tax_id: str | None
    address_line1: str | None
    address_line2: str | None
    city: str | None
    postal_code: str | None
    country_code: str | None
    base_currency: str
    fiscal_year_start_month: int
    fiscal_year_start_day: int
    iban: str | None
    bank_name: str | None
    logo_url: str | None
    role: str


class WorkspacePatch(BaseSchema):
    """RFC 7396 merge patch: absent => unchanged, null => clear (nullable fields only)."""

    business_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)] | None = None
    legal_name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None
    tax_id: Annotated[str, StringConstraints(max_length=64)] | None = None
    address_line1: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None
    address_line2: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None
    city: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] | None = None
    postal_code: Annotated[str, StringConstraints(strip_whitespace=True, max_length=20)] | None = None
    country_code: str | None = None
    base_currency: str | None = None
    fiscal_year_start_month: int | None = None
    fiscal_year_start_day: int | None = None
    iban: Annotated[str, StringConstraints(strip_whitespace=True, max_length=34)] | None = None
    bank_name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] | None = None
    logo_url: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2048)] | None = None

    @field_validator("country_code")
    @classmethod
    def _country(cls, value: str | None) -> str | None:
        return _check_country(value)

    @field_validator("base_currency")
    @classmethod
    def _currency(cls, value: str | None) -> str | None:
        return _check_currency(value)

    @field_validator("tax_id")
    @classmethod
    def _tax_id(cls, value: str | None) -> str | None:
        return normalise_tax_id(value)

    @field_validator("iban")
    @classmethod
    def _iban(cls, value: str | None) -> str | None:
        if value is None:
            return None
        compact = value.replace(" ", "").upper()
        if not IBAN_RE.match(compact):
            raise ValueError("must be a valid IBAN")
        return compact

    @field_validator("fiscal_year_start_month")
    @classmethod
    def _month(cls, value: int | None) -> int | None:
        if value is not None and not 1 <= value <= 12:
            raise ValueError("must be between 1 and 12")
        return value

    @field_validator("fiscal_year_start_day")
    @classmethod
    def _day(cls, value: int | None) -> int | None:
        # 28 keeps every later date-range query free of the Feb 29 edge case.
        if value is not None and not 1 <= value <= 28:
            raise ValueError("must be between 1 and 28")
        return value

    @model_validator(mode="after")
    def _no_explicit_nulls_on_required(self) -> "WorkspacePatch":
        # business_name / base_currency / fiscal_year_* are NOT NULL: sending null is a client bug,
        # not a request to clear the column.
        required = ("business_name", "base_currency", "fiscal_year_start_month", "fiscal_year_start_day")
        for field in required:
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self
