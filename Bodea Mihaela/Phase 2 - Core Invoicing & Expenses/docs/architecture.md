# Architecture

## 1. Container view

```text
┌──────────────┐   HTTPS + JWT    ┌──────────────────────────────┐      ┌──────────────────┐
│  SPA / Next  │ ───────────────► │  FastAPI (backend/app)       │ ───► │ PostgreSQL 17    │
│  (Phase 1:   │ ◄─────────────── │  routers → services →        │      │ NUMERIC money,   │
│  auth,       │   JSON + cookie  │  workspace-scoped repos      │      │ UUID keys        │
│  profile,    │                  │                              │      └──────────────────┘
│  clients)    │                  │  state: hasher, token codec, │
└──────────────┘                  │         login rate limiter   │
                                  └──────────────────────────────┘
                                             ▲
                                  Alembic migrations (0001_phase1_foundation)
```

Phase 1 has no queue, no object storage and no OCR worker; those appear in Phases 3–4 as separate
containers alongside this same API image.

## 2. Request lifecycle

1. **CORS** middleware (origins from `ALLOWED_ORIGINS`).
2. **Write guard** (`app.main.write_guard`): any non-`GET/HEAD/OPTIONS` request carrying an
   `accountant` access token is rejected with `403 read_only_role`, except for `/api/auth/*` where an
   accountant must still be able to log out or refresh.
3. **Authentication dependency** (`app.security.dependencies.get_current_context`): decodes the JWT,
   re-loads the user and the membership row, and builds `CurrentContext(user, workspace_id, role)`.
   Re-validating the membership on every request is what makes revocation effective immediately.
4. **Role dependency**: write routes declare `OwnerContext` (= `require_owner`), so a non-owner fails
   closed even if the middleware were bypassed.
5. **Router → service → repository**: services own transactions and audit writes; repositories own the
   `workspace_id` predicate.

## 3. Layers and their responsibilities

| Layer | Files | Responsibility | Must not |
| :--- | :--- | :--- | :--- |
| Router | `app/modules/*/router.py` | HTTP shape, status codes, cookie handling | touch SQL, decide authorization beyond the dependency |
| Schema | `app/schemas/*.py` | validation, normalisation, serialisation | import ORM models |
| Service | `app/modules/*/service.py` | transactions, business rules, audit entries | build SQL filtering by tenant |
| Repository | `app/modules/clients/repository.py` | tenant-scoped queries, keyset pagination | enforce roles |
| Model | `app/models/*.py` | mapping, enum value storage, column types | contain business rules |

The split exists so that **tenancy can be reviewed in one place** (repositories) and **authorization in
another** (dependencies + middleware), rather than being re-derived in every handler.

## 4. Configuration and secrets

`app.config.Settings` (pydantic-settings) reads `.env` at the project root. `validate_for_env()` runs at
app construction and refuses to start with the placeholder JWT secret outside `ENV=local`, so a copied
`.env` cannot reach a shared environment. Alembic uses the same settings (`migrations/env.py`) unless a
URL is injected programmatically — there is exactly one database URL in the system.

## 5. Data ownership and growth path

- Phase 2 adds `invoices`, `invoice_items` with `client_id → clients(id) ON DELETE RESTRICT`; the client
  soft delete becomes a hard `409 client_has_invoices`.
- Phase 3 adds `receipts` + an OCR worker; receipts reference `expenses`, never the reverse.
- Phase 4 adds `exchange_rates` and fills `exchange_rate` columns created nullable in Phase 1.
- Phase 5 adds the accountant invite endpoints on top of `workspace_members` columns that already exist
  (`invited_by`, `invited_at`, `expires_at`, `revoked_at`).

## 6. Operational notes

- `/healthz` returns `{status, env}` — used by Docker health checks and load balancers.
- Logs are structured enough to correlate a request with its audit entry (`X-Request-Id` is accepted
  and exposed).
- The login rate limiter is in-process memory; running more than one API worker requires moving it to
  Redis **before** going live, otherwise limits are per worker.
