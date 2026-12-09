from __future__ import annotations

import logging
import uuid

from fastapi import Request

logger = logging.getLogger("app.audit")


def client_ip(request: Request) -> str | None:
    """Real client IP for audit rows and rate limiting.

    Behind a reverse proxy (the shipped docker-compose setup) `request.client.host` is the proxy.
    X-Forwarded-For is honoured only for its first hop; deploy behind a trusted proxy that overwrites
    the header, never a client-controlled one.
    """
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip() or None
    return request.client.host if request.client else None


def request_id(request: Request) -> str:
    return getattr(request.state, "request_id", uuid.uuid4().hex)


def log_event(event: str, **fields: object) -> None:
    """Structured, single-line audit logging for events that need no DB row."""
    payload = " ".join(f"{key}={value}" for key, value in fields.items())
    logger.info("%s %s", event, payload)
