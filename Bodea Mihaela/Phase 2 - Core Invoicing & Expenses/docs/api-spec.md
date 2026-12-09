# API specification — Phase 2

The machine-readable contract is generated from the running app and committed as
[`openapi.json`](openapi.json) (refresh with `python -c "from app.main import create_app; ..."`).
Interactive docs: `http://127.0.0.1:8000/docs`.

Base URL: `/api`. All bodies are JSON; all timestamps are ISO-8601 UTC.

## Error envelope

Every non-2xx response looks like this, so the frontend needs exactly one error handler:

```json
{
  "error": {
    "code": "validation_error",
    "message": "Invalid request.",
    "details": [{ "field": "body.default_currency", "message": "must be a 3-letter ISO 4217 code" }]
  }
}
```

| HTTP | `code` | When |
| :--- | :--- | :--- |
| 400 | `invalid_or_expired_token` | password-reset token unknown, used or expired |
| 401 | `not_authenticated` | no bearer token |
| 401 | `invalid_token` | malformed/expired JWT, inactive user, or no longer a valid membership |
| 401 | `invalid_credentials` | wrong email **or** password (identical body for both) |
| 401 | `invalid_refresh` | refresh token unknown, expired, revoked, or replayed |
| 403 | `read_only_role` | accountant attempted a write, or asked for deleted rows |
| 403 | `no_workspace` | authenticated user without a workspace membership |
| 404 | `client_not_found`, `workspace_not_found` | missing **or** in another workspace |
| 409 | `email_taken` | registration with an existing email |
| 422 | `validation_error`, `invalid_cursor` | schema validation, unknown field, malformed cursor |
| 429 | `too_many_attempts` | login rate limit for this `(IP, email)` |

## Authentication

| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/auth/register` | – | Creates user **+ workspace + owner membership** in one transaction and returns a token pair. |
| `POST` | `/auth/login` | – | Returns a token pair; re-hashes the password if Argon2 parameters changed. |
| `POST` | `/auth/refresh` | refresh token (cookie or body) | Rotates the refresh token; replaying a rotated token revokes the family. |
| `POST` | `/auth/logout` | refresh token | Revokes the presented token, clears the cookie, `204`. |
| `POST` | `/auth/password/forgot` | – | Always `202`; the token is returned only when `ENV` is `local`/`test`. |
| `POST` | `/auth/password/reset` | – | Single-use token; revokes every refresh token for the user. |
| `GET` | `/auth/me` | bearer | `{ user, workspace, role }` — the SPA bootstrap call. |

```http
POST /api/auth/register
{ "email": "ana@example.com", "password": "at-least-10-chars",
  "full_name": "Ana Pop", "business_name": "Ana Pop Studio", "base_currency": "EUR" }
```

```json
201 Created
{
  "access_token": "eyJhbGciOi...",
  "token_type": "bearer",
  "expires_in": 900,
  "refresh_token": "8Xr2...",
  "user": { "id": "…", "email": "ana@example.com", "full_name": "Ana Pop" },
  "workspace": { "id": "…", "business_name": "Ana Pop Studio",
                 "base_currency": "EUR", "fiscal_year_start_month": 1, "fiscal_year_start_day": 1 },
  "role": "owner"
}
```

Access token claims: `sub` (user id), `ws` (workspace id), `role`, `iat`, `exp`, `jti`.
Two cookies are set on login/register:

| Cookie | Flags | Purpose |
| :--- | :--- | :--- |
| `refresh_token` | `HttpOnly; SameSite=Lax; Path=/api/auth` | the secret — never readable by JavaScript |
| `has_session=1` | `SameSite=Lax; Path=/` (no secret) | lets the SPA skip the `/auth/refresh` probe when no session can exist, so an anonymous page load does not log a 401 |

`POST /auth/logout` clears both.

## Workspace profile

| Method | Path | Role | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/workspace` | any member | Full business profile, including banking details and fiscal year. |
| `PATCH` | `/workspace` | owner | **Merge patch**: absent = unchanged, `null` = clear (nullable fields only). |

Writable fields: `business_name`, `legal_name`, `tax_id`, `address_line1`, `address_line2`, `city`,
`postal_code`, `country_code`, `base_currency`, `fiscal_year_start_month`, `fiscal_year_start_day`,
`iban`, `bank_name`, `logo_url`.

Validation highlights: ISO-4217 currency, ISO-3166-1 country, IBAN (spaces stripped, upper-cased),
`fiscal_year_start_day ≤ 28`, and `null` is rejected for `business_name`/`base_currency`/fiscal fields.

```http
PATCH /api/workspace
{ "city": "Cluj-Napoca", "iban": "ro49 aaaa 1b31 0075 9384 0000", "legal_name": null }
```

## Clients

| Method | Path | Role | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/clients` | any member | Keyset-paginated list. |
| `POST` | `/clients` | owner | `201` with the created client. |
| `GET` | `/clients/{id}` | any member | Single client (`effective_currency` resolved). |
| `PATCH` | `/clients/{id}` | owner | Merge patch. |
| `DELETE` | `/clients/{id}` | owner | Soft delete (`status → archived`), `204`. |

List parameters: `q` (searches `name`, `email`, `tax_id`), `cursor` (opaque, from `next_cursor`),
`limit` (1–100, default 25), `include_deleted` (owner only).

```json
GET /api/clients?limit=2
{
  "items": [
    { "id": "…", "name": "Acme Consulting SRL", "email": "billing@acme.example",
      "tax_id": "RO123456789", "country_code": "RO", "default_currency": "RON",
      "effective_currency": "RON", "payment_terms_days": 30, "notes": null,
      "status": "active", "is_deleted": false,
      "created_at": "2026-12-02T17:17:52+00:00", "updated_at": "2026-12-02T17:17:52+00:00" }
  ],
  "next_cursor": "eyJjcmVhdGVkX2F0Ijoi…"
}
```

Create body (only `name` is required):

```http
POST /api/clients
{ "name": "Acme Consulting SRL", "email": "billing@acme.example", "tax_id": "RO 123 456 789",
  "city": "Cluj-Napoca", "country_code": "ro", "default_currency": "ron", "payment_terms_days": 30 }
```

Notes:

- `effective_currency` = `default_currency` if set, else the workspace `base_currency`.
- Unknown fields are rejected with `422` (typos fail loudly).
- Cursors are stable under concurrent inserts because they encode `(created_at, id)`.

## Invoices (Phase 2)

| Method | Path | Role | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/invoices` | any member | Keyset-paginated list (`status`, `client_id`, `q`, `cursor`, `limit`). |
| `GET` | `/invoices/summary` | any member | Counts and base-currency totals (`paid`, `outstanding`, `overdue`). |
| `POST` | `/invoices` | owner | Create draft invoice (`201`); auto-increments `INV-YYYY-NNNN` and derives defaults from client. |
| `GET` | `/invoices/{id}` | any member | Single invoice with line items. |
| `PATCH` | `/invoices/{id}` | owner | Update draft invoice (`409 invoice_not_editable` once issued). |
| `DELETE` | `/invoices/{id}` | owner | Delete draft invoice (`204`; `409 invoice_not_deletable` once issued). |
| `POST` | `/invoices/{id}/send` | owner | Transition `draft` → `sent`. |
| `POST` | `/invoices/{id}/mark-paid` | owner | Transition `sent` / `overdue` → `paid`. |
| `POST` | `/invoices/{id}/mark-overdue` | owner | Transition `sent` → `overdue`. |
| `POST` | `/invoices/{id}/cancel` | owner | Transition `draft` / `sent` / `overdue` → `cancelled`. |
| `GET` | `/invoices/{id}/pdf` | any member | Downloadable A4 PDF (`application/pdf`). |

## Expenses (Phase 2)

| Method | Path | Role | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/expenses` | any member | Keyset-paginated list (`q`, `category`, `is_deductible`, `from`, `to`, `cursor`, `limit`). |
| `GET` | `/expenses/summary` | any member | Total, deductible, and input tax amounts in workspace base currency. |
| `POST` | `/expenses` | owner | Log a manual expense (`201`). |
| `GET` | `/expenses/{id}` | any member | Single expense. |
| `PATCH` | `/expenses/{id}` | owner | Merge patch. |
| `DELETE` | `/expenses/{id}` | owner | Delete expense (`204`). |

## Meta

| Method | Path | Description |
| :--- | :--- | :--- |
| `GET` | `/healthz` | `{ "status": "ok", "env": "local" }` for container health checks. |

## Reserved for Phases 3–5

Recurring schedules, receipt upload / OCR review, exchange rate integration, tax report exports, and
accountant invite endpoints are implemented in Phases 3–5.
