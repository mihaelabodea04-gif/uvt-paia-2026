from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import Field, StringConstraints, field_validator, model_validator

from app.schemas.common import CURRENCY_RE, BaseSchema, normalise_currency


class InvoiceItemIn(BaseSchema):
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    quantity: Decimal = Field(gt=Decimal("0"), max_digits=12, decimal_places=2)
    unit_price: Decimal = Field(ge=Decimal("0"), max_digits=12, decimal_places=2)
    tax_rate: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"), le=Decimal("100"), max_digits=5, decimal_places=2)


class InvoiceItemOut(BaseSchema):
    id: str
    position: int
    description: str
    quantity: str
    unit_price: str
    tax_rate: str
    line_subtotal: str
    line_tax: str
    line_total: str


class InvoiceCreate(BaseSchema):
    client_id: uuid.UUID
    issue_date: date | None = None
    due_date: date | None = None
    currency: Annotated[str, StringConstraints(min_length=3, max_length=3)] | None = None
    discount_type: Literal["none", "percent", "fixed"] = "none"
    discount_value: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"), max_digits=12, decimal_places=2)
    notes: Annotated[str, StringConstraints(max_length=4000)] | None = None
    items: list[InvoiceItemIn] = Field(min_length=1, max_length=100)

    @field_validator("currency")
    @classmethod
    def _currency(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalised = normalise_currency(value)
        if not normalised or not CURRENCY_RE.match(normalised):
            raise ValueError("must be a 3-letter ISO 4217 code")
        return normalised

    @model_validator(mode="after")
    def _validate_dates_and_discount(self) -> "InvoiceCreate":
        if self.issue_date and self.due_date and self.due_date < self.issue_date:
            raise ValueError("due_date cannot be before issue_date")
        if self.discount_type == "percent" and self.discount_value > Decimal("100"):
            raise ValueError("percentage discount cannot exceed 100")
        return self


class InvoicePatch(BaseSchema):
    """Merge-style update allowed while an invoice is in draft status."""

    client_id: uuid.UUID | None = None
    issue_date: date | None = None
    due_date: date | None = None
    currency: Annotated[str, StringConstraints(min_length=3, max_length=3)] | None = None
    discount_type: Literal["none", "percent", "fixed"] | None = None
    discount_value: Decimal | None = Field(default=None, ge=Decimal("0"), max_digits=12, decimal_places=2)
    notes: Annotated[str, StringConstraints(max_length=4000)] | None = None
    items: list[InvoiceItemIn] | None = Field(default=None, min_length=1, max_length=100)

    @field_validator("currency")
    @classmethod
    def _currency(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalised = normalise_currency(value)
        if not normalised or not CURRENCY_RE.match(normalised):
            raise ValueError("must be a 3-letter ISO 4217 code")
        return normalised

    @model_validator(mode="after")
    def _no_null_for_required(self) -> "InvoicePatch":
        for field in ("client_id", "issue_date", "due_date", "currency", "discount_type", "discount_value", "items"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        if self.discount_type == "percent" and self.discount_value is not None and self.discount_value > Decimal("100"):
            raise ValueError("percentage discount cannot exceed 100")
        return self


class InvoiceOut(BaseSchema):
    id: str
    client_id: str
    client_name: str
    invoice_number: str
    status: str
    is_overdue: bool
    issue_date: str
    due_date: str
    currency: str
    exchange_rate: str | None
    subtotal: str
    discount_type: str
    discount_value: str
    discount_total: str
    tax_total: str
    total: str
    base_currency_total: str | None
    notes: str | None
    sent_at: str | None
    paid_at: str | None
    cancelled_at: str | None
    pdf_url: str
    created_at: str
    updated_at: str
    items: list[InvoiceItemOut]


class InvoiceSummaryOut(BaseSchema):
    total_count: int
    draft_count: int
    sent_count: int
    paid_count: int
    overdue_count: int
    cancelled_count: int
    base_currency: str
    paid_base_total: str
    outstanding_base_total: str
    overdue_base_total: str
