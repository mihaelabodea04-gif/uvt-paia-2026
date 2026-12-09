from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import EmailStr, Field, StringConstraints, field_validator, model_validator

from app.schemas.common import (
    BaseSchema,
    CURRENCY_RE,
    normalise_currency,
    normalise_email,
)

TrimmedName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
CurrencyCode = Annotated[str, StringConstraints(min_length=3, max_length=3)]


class RegisterRequest(BaseSchema):
    email: EmailStr
    password: str = Field(min_length=10, max_length=256)
    full_name: TrimmedName
    business_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    base_currency: CurrencyCode = "EUR"

    @field_validator("email")
    @classmethod
    def _normalise_email(cls, value: str) -> str:
        return normalise_email(value)

    @field_validator("base_currency")
    @classmethod
    def _validate_currency(cls, value: str) -> str:
        normalised = normalise_currency(value)
        if not normalised or not CURRENCY_RE.match(normalised):
            raise ValueError("must be a 3-letter ISO 4217 code")
        return normalised


class LoginRequest(BaseSchema):
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)

    @field_validator("email")
    @classmethod
    def _normalise_email(cls, value: str) -> str:
        return normalise_email(value)


class RefreshRequest(BaseSchema):
    # Optional in the body: browsers use the HttpOnly cookie, CLI clients may post it explicitly.
    refresh_token: str | None = None


class PasswordForgotRequest(BaseSchema):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def _normalise_email(cls, value: str) -> str:
        return normalise_email(value)


class PasswordResetRequest(BaseSchema):
    token: str = Field(min_length=10, max_length=256)
    new_password: str = Field(min_length=10, max_length=256)


class UserOut(BaseSchema):
    id: str
    email: str
    full_name: str


class WorkspaceOut(BaseSchema):
    id: str
    business_name: str
    base_currency: str
    fiscal_year_start_month: int
    fiscal_year_start_day: int


class TokenPairOut(BaseSchema):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


class AuthResponse(BaseSchema):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    refresh_token: str
    user: UserOut
    workspace: WorkspaceOut
    role: Literal["owner", "accountant"]


class MeResponse(BaseSchema):
    user: UserOut
    workspace: WorkspaceOut
    role: Literal["owner", "accountant"]


class PasswordForgotResponse(BaseSchema):
    status: str = "accepted"
    # Only populated in ENV=local so the flow is testable without SMTP.
    reset_token: str | None = None
