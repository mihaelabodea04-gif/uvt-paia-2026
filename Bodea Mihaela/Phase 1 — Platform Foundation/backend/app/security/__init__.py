from __future__ import annotations

from app.config import Settings
from app.security.tokens import (
    AccessTokenCodec,
    PasswordHasher,
    generate_opaque_token,
    hash_opaque_token,
    validate_password_policy,
)

__all__ = [
    "AccessTokenCodec",
    "PasswordHasher",
    "generate_opaque_token",
    "hash_opaque_token",
    "validate_password_policy",
    "build_password_hasher",
]


def build_password_hasher(settings: Settings) -> PasswordHasher:
    return PasswordHasher(settings)
