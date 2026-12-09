from __future__ import annotations

import hashlib
import secrets
import uuid
from collections.abc import Callable
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher as _Argon2
from argon2.exceptions import InvalidHashError, VerificationError

from app.config import Settings

# --------------------------------------------------------------------------- #
# Passwords
# --------------------------------------------------------------------------- #

MIN_PASSWORD_LENGTH = 10


class PasswordHashingError(Exception):
    pass


class PasswordHasher:
    """Argon2id wrapper. Hashes carry their algorithm id, so a bcrypt->argon2
    migration can be added later by prefix-sniffing in verify()."""

    def __init__(self, settings: Settings) -> None:
        self._hasher = _Argon2(
            time_cost=settings.argon2_time_cost,
            memory_cost=settings.argon2_memory_cost,
        )

    def hash(self, password: str) -> str:
        return self._hasher.hash(password)

    def verify(self, password_hash: str, password: str) -> bool:
        try:
            return self._hasher.verify(password_hash, password)
        except (VerificationError, InvalidHashError):
            return False

    def needs_rehash(self, password_hash: str) -> bool:
        return self._hasher.check_needs_rehash(password_hash)


def validate_password_policy(password: str) -> list[str]:
    problems: list[str] = []
    if len(password) < MIN_PASSWORD_LENGTH:
        problems.append(f"password must be at least {MIN_PASSWORD_LENGTH} characters")
    if password.strip() == "":
        problems.append("password must not be blank")
    return problems


# --------------------------------------------------------------------------- #
# Opaque tokens (refresh / password reset)
# --------------------------------------------------------------------------- #


def generate_opaque_token() -> str:
    return secrets.token_urlsafe(32)


def hash_opaque_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------- #
# Access tokens (JWT)
# --------------------------------------------------------------------------- #


class TokenError(Exception):
    pass


class AccessTokenCodec:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._now: Callable[[], datetime] = lambda: datetime.now(timezone.utc)

    def encode(
        self,
        *,
        user_id: uuid.UUID,
        workspace_id: uuid.UUID,
        role: str,
        now: datetime | None = None,
    ) -> str:
        issued = now or self._now()
        payload = {
            "sub": str(user_id),
            "ws": str(workspace_id),
            "role": role,
            "iat": int(issued.timestamp()),
            "exp": int(
                (issued + timedelta(minutes=self._settings.access_token_ttl_minutes)).timestamp()
            ),
            "jti": uuid.uuid4().hex,
        }
        return jwt.encode(payload, self._settings.jwt_secret, algorithm=self._settings.jwt_algorithm)

    def decode(self, token: str) -> dict:
        try:
            return jwt.decode(
                token,
                self._settings.jwt_secret,
                algorithms=[self._settings.jwt_algorithm],
                options={"require": ["sub", "ws", "role", "exp", "iat"]},
            )
        except jwt.PyJWTError as exc:  # expired, bad signature, malformed...
            raise TokenError(str(exc)) from exc
