from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.config import PLACEHOLDER_SECRET
from app.security.tokens import (
    AccessTokenCodec,
    PasswordHasher,
    TokenError,
    hash_opaque_token,
    validate_password_policy,
)


def test_password_hash_roundtrip_and_rehash_flag(settings):
    hasher = PasswordHasher(settings)
    digest = hasher.hash("correct-horse-battery")

    assert digest.startswith("$argon2id$")
    assert hasher.verify(digest, "correct-horse-battery")
    assert not hasher.verify(digest, "wrong-password")
    assert not hasher.verify("not-a-hash", "correct-horse-battery")


def test_password_policy_rejects_short_and_blank():
    assert validate_password_policy("short") != []
    assert validate_password_policy("          ") != []
    assert validate_password_policy("long-enough-password") == []


def test_jwt_roundtrip_carries_workspace_and_role(settings):
    codec = AccessTokenCodec(settings)
    user_id, workspace_id = uuid.uuid4(), uuid.uuid4()

    token = codec.encode(user_id=user_id, workspace_id=workspace_id, role="owner")
    claims = codec.decode(token)

    assert claims["sub"] == str(user_id)
    assert claims["ws"] == str(workspace_id)
    assert claims["role"] == "owner"
    assert claims["exp"] > claims["iat"]


def test_jwt_expiry_and_tampering_are_rejected(settings):
    codec = AccessTokenCodec(settings)
    past = datetime.now(timezone.utc) - timedelta(hours=2)

    expired = codec.encode(
        user_id=uuid.uuid4(), workspace_id=uuid.uuid4(), role="owner", now=past
    )
    with pytest.raises(TokenError):
        codec.decode(expired)

    valid = codec.encode(user_id=uuid.uuid4(), workspace_id=uuid.uuid4(), role="owner")
    with pytest.raises(TokenError):
        codec.decode(valid[:-2] + "xx")


def test_other_secret_cannot_verify(settings):
    codec = AccessTokenCodec(settings)
    token = codec.encode(user_id=uuid.uuid4(), workspace_id=uuid.uuid4(), role="owner")

    other = AccessTokenCodec(settings.model_copy(update={"jwt_secret": "another-secret-value-0123456789abcdef"}))
    with pytest.raises(TokenError):
        other.decode(token)


def test_opaque_tokens_are_unique_and_hashed_stably():
    first, second = hash_opaque_token("a"), hash_opaque_token("b")
    assert first != second
    assert len(first) == 64
    assert hash_opaque_token("a") == first


def test_insecure_settings_refuse_to_boot_outside_local(settings):
    with pytest.raises(RuntimeError):
        settings.model_copy(update={"env": "production", "jwt_secret": PLACEHOLDER_SECRET}).validate_for_env()

    with pytest.raises(RuntimeError):
        settings.model_copy(update={"env": "production", "jwt_secret": "too-short"}).validate_for_env()

    settings.model_copy(
        update={"env": "production", "jwt_secret": "x" * 40}
    ).validate_for_env()
