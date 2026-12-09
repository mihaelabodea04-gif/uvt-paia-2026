from __future__ import annotations

from typing import Annotated

from pydantic import EmailStr, StringConstraints, field_validator, model_validator

from app.schemas.common import (
    BaseSchema,
    CURRENCY_RE,
    COUNTRY_RE,
    normalise_country,
    normalise_currency,
    normalise_email,
    normalise_tax_id,
)

CountryCode = Annotated[str, StringConstraints(min_length=2, max_length=2)]


class ClientBase(BaseSchema):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    email: EmailStr | None = None
    tax_id: Annotated[str, StringConstraints(max_length=64)] | None = None
    contact_name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] | None = None
    phone: Annotated[str, StringConstraints(strip_whitespace=True, max_length=40)] | None = None
    address_line1: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None
    address_line2: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None
    city: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] | None = None
    postal_code: Annotated[str, StringConstraints(strip_whitespace=True, max_length=20)] | None = None
    country_code: CountryCode | None = None
    default_currency: Annotated[str, StringConstraints(min_length=3, max_length=3)] | None = None
    payment_terms_days: int = 15
    notes: Annotated[str, StringConstraints(max_length=4000)] | None = None

    @field_validator("email")
    @classmethod
    def _email(cls, value: str | None) -> str | None:
        return normalise_email(value) if value else None

    @field_validator("tax_id")
    @classmethod
    def _tax_id(cls, value: str | None) -> str | None:
        return normalise_tax_id(value)

    @field_validator("country_code")
    @classmethod
    def _country(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalised = normalise_country(value)
        if not normalised or not COUNTRY_RE.match(normalised):
            raise ValueError("must be a 2-letter ISO 3166-1 code")
        return normalised

    @field_validator("default_currency")
    @classmethod
    def _currency(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalised = normalise_currency(value)
        if not normalised or not CURRENCY_RE.match(normalised):
            raise ValueError("must be a 3-letter ISO 4217 code")
        return normalised

    @field_validator("payment_terms_days")
    @classmethod
    def _terms(cls, value: int) -> int:
        if not 0 <= value <= 365:
            raise ValueError("must be between 0 and 365 days")
        return value


class ClientCreate(ClientBase):
    pass


class ClientPatch(ClientBase):
    """Merge patch over the same field set; everything defaults to "unchanged"."""

    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)] | None = None
    payment_terms_days: int | None = None

    @model_validator(mode="after")
    def _no_null_for_required(self) -> "ClientPatch":
        for field in ("name", "payment_terms_days"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class ClientOut(BaseSchema):
    id: str
    name: str
    email: str | None
    tax_id: str | None
    contact_name: str | None
    phone: str | None
    address_line1: str | None
    address_line2: str | None
    city: str | None
    postal_code: str | None
    country_code: str | None
    default_currency: str | None
    effective_currency: str
    payment_terms_days: int
    notes: str | None
    status: str
    is_deleted: bool
    created_at: str
    updated_at: str
