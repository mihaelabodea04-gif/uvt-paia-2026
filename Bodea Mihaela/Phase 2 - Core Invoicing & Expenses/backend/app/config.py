from __future__ import annotations

from functools import lru_cache
from typing import Annotated, Any, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

PLACEHOLDER_SECRET = "change-me-in-local-dev-only"


class Settings(BaseSettings):
    """Runtime configuration loaded from environment / .env.

    Phase 1 rule: the app refuses to boot with the placeholder JWT secret unless ENV=local
    (see validate_for_env), so a copied .env can never reach a shared environment.
    """

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"), env_file_encoding="utf-8", extra="ignore"
    )

    env: Literal["local", "test", "production"] = "local"
    log_level: str = "INFO"

    database_url: str = "sqlite+pysqlite:///./ledger.db"

    jwt_secret: str = PLACEHOLDER_SECRET
    jwt_algorithm: str = "HS256"
    access_token_ttl_minutes: int = 15
    refresh_token_ttl_days: int = 30
    password_reset_ttl_minutes: int = 30

    argon2_time_cost: int = 3
    argon2_memory_cost: int = 65536

    # NoDecode: without it pydantic-settings JSON-decodes list fields from env *before* validators run,
    # so the natural `ALLOWED_ORIGINS=http://a,http://b` would crash the app at boot.
    allowed_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:3000"]
    )
    rate_limit_login_attempts: int = 10
    rate_limit_window_seconds: int = 900

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: Any) -> Any:
        if not isinstance(value, str):
            return value
        text = value.strip()
        if text.startswith("["):
            import json

            return json.loads(text)  # still accept a JSON array
        return [item.strip() for item in text.split(",") if item.strip()]

    def validate_for_env(self) -> None:
        if self.env != "local" and self.jwt_secret == PLACEHOLDER_SECRET:
            raise RuntimeError(
                "JWT_SECRET must be set to a strong random value when ENV is not 'local'."
            )
        if len(self.jwt_secret) < 32 and self.env != "local":
            raise RuntimeError("JWT_SECRET must be at least 32 characters long.")


@lru_cache
def get_settings() -> Settings:
    return Settings()
