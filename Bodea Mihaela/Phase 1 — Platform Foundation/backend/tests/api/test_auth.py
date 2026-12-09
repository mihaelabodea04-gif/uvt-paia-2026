from __future__ import annotations

from tests.conftest import REGISTER_PAYLOAD, auth_headers


def test_register_creates_user_workspace_and_owner_role(client):
    body = client.post("/api/auth/register", json=REGISTER_PAYLOAD).json()

    assert body["role"] == "owner"
    assert body["user"]["email"] == REGISTER_PAYLOAD["email"]
    assert body["workspace"]["business_name"] == "Bodea Studio"
    assert body["workspace"]["base_currency"] == "EUR"
    assert body["token_type"] == "bearer"
    assert body["expires_in"] > 0


def test_register_returns_409_for_duplicate_email_case_insensitive(client):
    client.post("/api/auth/register", json=REGISTER_PAYLOAD)
    response = client.post(
        "/api/auth/register", json={**REGISTER_PAYLOAD, "email": "FREELANCER@example.com"}
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "email_taken"


def test_register_rejects_short_password(client):
    response = client.post("/api/auth/register", json={**REGISTER_PAYLOAD, "password": "short"})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    fields = {detail["field"] for detail in response.json()["error"]["details"]}
    assert any("password" in field for field in fields)


def test_login_returns_tokens_and_me_is_workspace_scoped(client, owner):
    login = client.post(
        "/api/auth/login",
        json={"email": REGISTER_PAYLOAD["email"], "password": REGISTER_PAYLOAD["password"]},
    )
    assert login.status_code == 200

    me = client.get("/api/auth/me", headers=auth_headers(login.json()["access_token"]))
    assert me.status_code == 200
    assert me.json()["workspace"]["id"] == owner["workspace"]["id"]
    assert me.json()["role"] == "owner"


def test_login_failures_are_indistinguishable(client, owner):
    wrong_password = client.post(
        "/api/auth/login",
        json={"email": REGISTER_PAYLOAD["email"], "password": "not-the-password"},
    )
    unknown_email = client.post(
        "/api/auth/login",
        json={"email": "nobody@example.com", "password": "not-the-password"},
    )

    assert wrong_password.status_code == unknown_email.status_code == 401
    # The bodies must be indistinguishable up to the per-request correlation id.
    body_wrong = {k: v for k, v in wrong_password.json()["error"].items() if k != "request_id"}
    body_unknown = {k: v for k, v in unknown_email.json()["error"].items() if k != "request_id"}
    assert body_wrong == body_unknown


def test_me_requires_a_token(client):
    response = client.get("/api/auth/me")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "not_authenticated"


def test_refresh_rotates_and_replay_revokes_family(client, owner):
    first = owner["refresh_token"]

    rotated = client.post("/api/auth/refresh", json={"refresh_token": first})
    assert rotated.status_code == 200
    assert rotated.json()["access_token"]

    # Replaying the already-rotated token must fail and burn the family.
    replay = client.post("/api/auth/refresh", json={"refresh_token": first})
    assert replay.status_code == 401
    assert replay.json()["error"]["code"] == "invalid_refresh"

    fresh = client.post(
        "/api/auth/login",
        json={"email": REGISTER_PAYLOAD["email"], "password": REGISTER_PAYLOAD["password"]},
    ).json()["refresh_token"]
    assert client.post("/api/auth/refresh", json={"refresh_token": fresh}).status_code == 200


def test_logout_revokes_refresh_token(client, owner):
    token = owner["refresh_token"]

    assert client.post("/api/auth/logout", json={"refresh_token": token}).status_code == 204
    assert client.post("/api/auth/refresh", json={"refresh_token": token}).status_code == 401


def test_password_reset_is_single_use_and_revokes_sessions(client, owner):
    old_refresh = owner["refresh_token"]

    forgot = client.post("/api/auth/password/forgot", json={"email": REGISTER_PAYLOAD["email"]})
    assert forgot.status_code == 202
    reset_token = forgot.json()["reset_token"]  # exposed only in ENV=local/test

    reset = client.post(
        "/api/auth/password/reset",
        json={"token": reset_token, "new_password": "brand-new-password"},
    )
    assert reset.status_code == 204

    # session issued before the reset is gone
    assert client.post("/api/auth/refresh", json={"refresh_token": old_refresh}).status_code == 401
    # token cannot be reused
    again = client.post(
        "/api/auth/password/reset",
        json={"token": reset_token, "new_password": "another-password-1"},
    )
    assert again.status_code == 400

    login = client.post(
        "/api/auth/login",
        json={"email": REGISTER_PAYLOAD["email"], "password": "brand-new-password"},
    )
    assert login.status_code == 200


def test_forgot_password_does_not_leak_unknown_email(client):
    response = client.post("/api/auth/password/forgot", json={"email": "nobody@example.com"})

    assert response.status_code == 202
    assert response.json()["status"] == "accepted"


def test_login_is_rate_limited(client, owner):
    for _ in range(5):  # settings.rate_limit_login_attempts == 5 in tests
        client.post("/api/auth/login", json={"email": REGISTER_PAYLOAD["email"], "password": "bad-password"})

    response = client.post(
        "/api/auth/login",
        json={"email": REGISTER_PAYLOAD["email"], "password": REGISTER_PAYLOAD["password"]},
    )
    assert response.status_code == 429
    assert response.json()["error"]["code"] == "too_many_attempts"


def test_login_sets_session_hint_cookie_and_logout_clears_it(client, owner):
    """The SPA uses `has_session` (non-HttpOnly, no secret) to skip a pointless refresh probe on
    anonymous page loads. The real refresh token must stay HttpOnly."""
    login = client.post(
        "/api/auth/login",
        json={"email": REGISTER_PAYLOAD["email"], "password": REGISTER_PAYLOAD["password"]},
    )
    assert login.status_code == 200

    cookies = {cookie for header in login.headers.get_list("set-cookie") for cookie in [header.split(";")[0]]}
    set_cookie_headers = login.headers.get_list("set-cookie")
    refresh_header = next(h for h in set_cookie_headers if h.startswith("refresh_token="))
    hint_header = next(h for h in set_cookie_headers if h.startswith("has_session="))

    assert "httponly" in refresh_header.lower()
    assert "httponly" not in hint_header.lower()
    assert cookies  # both cookies present

    logout = client.post("/api/auth/logout")
    assert logout.status_code == 204
    cleared = " ".join(logout.headers.get_list("set-cookie"))
    assert "has_session=" in cleared
