from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import Field, StringConstraints, field_validator, model_validator

from app.schemas.common import CURRENCY_RE, BaseSchema, normalise_currency

EXPENSE_CATEGORIES = (
    "Software",
    "Hardware & Equipment",
    "Travel",
    "Office & Supplies",
    "Marketing",
    "Professional Services",
    "Utilities & Telecom",
    "Meals & Entertainment",
    "Other",
)


class ExpenseCreate(BaseSchema):
    vendor: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    category: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    expense_date: date
    currency: Annotated[str, StringConstraints(min_length=3, max_length=3)] | None = None
    amount: Decimal = Field(gt=Decimal("0"), max_digits=12, decimal_places=2)
    tax_amount: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"), max_digits=12, decimal_places=2)
    is_deductible: bool = True
    notes: Annotated[str, StringConstraints(max_length=4000)] | None = None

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
    def _validate_tax(self) -> "ExpenseCreate":
        if self.tax_amount > self.amount:
            raise ValueError("tax_amount cannot exceed amount")
        return self


class ExpensePatch(BaseSchema):
    vendor: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)] | None = None
    category: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)] | None = None
    expense_date: date | None = None
    currency: Annotated[str, StringConstraints(min_length=3, max_length=3)] | None = None
    amount: Decimal | None = Field(default=None, gt=Decimal("0"), max_digits=12, decimal_places=2)
    tax_amount: Decimal | None = Field(default=None, ge=Decimal("0"), max_digits=12, decimal_places=2)
    is_deductible: bool | None = None
    notes: Annotated[str, StringConstraints(max_length=4000)] | None = None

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
    def _no_null_for_required(self) -> "ExpensePatch":
        for field in ("vendor", "category", "expense_date", "currency", "amount", "tax_amount", "is_deductible"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        if self.amount is not None and self.tax_amount is not None and self.tax_amount > self.amount:
            raise ValueError("tax_amount cannot exceed amount")
        return self


class ExpenseOut(BaseSchema):
    id: str
    vendor: str
    category: str
    expense_date: str
    currency: str
    exchange_rate: str | None
    amount: str
    tax_amount: str
    base_currency_amount: str | None
    is_deductible: bool
    notes: str | None
    receipt_id: str | None
    created_at: str
    updated_at: str


class ExpenseSummaryOut(BaseSchema):
    total_count: int
    deductible_count: int
    base_currency: str
    total_base_amount: str
    deductible_base_amount: str
    total_base_tax: str
