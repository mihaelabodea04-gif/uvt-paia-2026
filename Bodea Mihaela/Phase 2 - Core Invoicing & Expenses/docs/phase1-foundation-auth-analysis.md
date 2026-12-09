# Phase 1 — Foundation & Auth: Technical Analysis

> **Scope of Phase 1** (from the roadmap in the brief): project setup, database schema, authentication,
> workspace profile, and client CRUD.

This document is the working analysis for that phase. It is deliberately *complex*: it settles the
decisions that Phase 2–5 would otherwise force us to re-open (money types, tenancy model, token strategy,
delete semantics), because those are exactly the things that are expensive to change once invoices and
expenses reference them.

---

## 1. Current state of the repository

| Fact | Detail |
| :--- | :--- |
| Repo layout | `README.md` (course project list), `calculator/` (unrelated exercise), `Bodea Mihaela/Invoicing and expense platform for freelancers` (the brief), `Bodea Mihaela/Phase 1 — Platform Foundation/` (this implementation). |
| Brief | `Bodea Mihaela/Invoicing and expense platform for freelancers` — a single Markdown document. |
| Backend / frontend code before Phase 1 | **None.** Phase 1 starts from zero. |
| Branch | `Mihaela-Bodea` (tracks `origin`). |
| Available toolchain (at start) | Python **3.13.17** + pip 26.2.2. **Node/npm, Docker and a local PostgreSQL were not installed** on this machine (the `node` on `PATH` is a VS Code shim, not a runtime; `winget` is unusable in this non-interactive session). |
| Toolchain now | Resolved **without admin rights**: Node.js **22.23.5** and PostgreSQL **17.12** server binaries live in `Phase 1 — Platform Foundation/.tools/` (gitignored, re-installable with `.\setup-tools.ps1`). Docker remains unavailable. |

### Consequence for the stack choice

The brief lists both a Node and a Python backend. The backend is **Python / FastAPI** — chosen for typed
models, generated OpenAPI, and a mature migration story for a financial schema:

| Concern | Choice | Why |
| :--- | :--- | :--- |
| API | **FastAPI** | Typed request/response models, OpenAPI generated for free (used as the frontend contract and exported as `docs/openapi.json`), dependency injection fits per-request DB sessions and the RBAC decorators. |
| ORM | **SQLAlchemy 2.0 (typed `Mapped[...]`) + Alembic** | Explicit migration history is required for a financial schema; typed models keep the domain readable. |
| DB | **PostgreSQL 17** (portable build in `.tools/`, or `docker-compose.yml`), `NUMERIC` for all money | `DECIMAL/NUMERIC` is non-negotiable for money. SQLite stays as the fast default test target; the same suite also runs against PostgreSQL. |
| Validation | **Pydantic v2** | Decimal-aware coercion, `EmailStr`, strict extra-field rejection. |
| Auth | **JWT access token + rotating refresh token** (HS256, PyJWT) | Stateless for the API, revocable via an `auth_tokens` table. |
| Hashing | **Argon2id** (`argon2-cffi`) | Hashes stored *with* their algorithm id so bcrypt→argon2 migration stays possible. |
| Frontend | **React 18 + TypeScript + Vite** | Delivers login, registration, the workspace profile form and client CRUD; typed against the same contract as the API. |

> **Environment note (resolved):** Node and PostgreSQL were installed into `.tools/` rather than globally —
> no admin rights, no Windows service, nothing outside this folder. The portable distribution ships *server*
> binaries only, so database creation and readiness probes go through `psycopg` (`backend/scripts/create_dev_db.py`,
> `db.ps1`) instead of `psql`. `docker-compose.yml` is kept as the production-shaped alternative but is still
> unverified on this machine because Docker is absent.

---

## 2. Decisions taken in Phase 1 (and *why they matter later*)

### 2.1 Multi-tenancy: the workspace is the tenant boundary

Every business table carries `workspace_id`, and **every** query is scoped by the workspace resolved from
the token — never from a request parameter. Rationale: the accountant role (Phase 5) is a *workspace
membership*, so authorization naturally reduces to `membership(workspace_id, current_user)`.

- One user → many workspaces (the schema allows it even though the MVP UI creates exactly one on
  registration). This avoids a data migration if a freelancer ever owns two businesses.
- Registration creates `user + workspace + owner membership` in **one transaction**. A user without a
  workspace is an invalid state that would otherwise surface as "empty dashboard" bugs.

### 2.2 Roles now, accountant later

`workspace_members.role` is an enum `owner | accountant`. Phase 1 only *creates* `owner` rows and enforces
`require_owner`; the `accountant` value, `invited_at`, `expires_at` and `revoked_at` columns exist from day
one so Phase 5 adds endpoints, not a migration of live data.

Read-only enforcement is **deny-by-default on non-GET verbs**; it is implemented as middleware plus explicit
dependencies now, and simply has no accountant members to apply to yet.

### 2.3 Money and rates

- All monetary columns are `NUMERIC(18, 2)`, unit prices and rates `NUMERIC(18, 6)`, quantities
  `NUMERIC(18, 4)`. Python side uses `Decimal` end-to-end; floats are forbidden (a review rule in Phase 1,
  a test asserting `Decimal` round-trips in Phase 2).
- Currency is a `CHAR(3)` ISO-4217 code. An ISO currency table is *not* introduced in Phase 1 (no reporting
  yet), but the column shape is final.
- `exchange_rate` is nullable in `invoices`/`expenses`: it is filled at the transaction date in Phase 4.
  When it is null, "base amount" is computed on read, so we never persist a `0` that silently poisons sums.

### 2.4 Identity and authentication

- **Email is the login identity**, stored lowercase-normalised. Registration returns `409 Conflict` for a
  duplicate (not a silent success), because a silent success would confuse the user while giving no defence.
- Email verification is out of scope, but `email_verified_at` exists so the flow is additive later.
- **Secrets:** `JWT_SECRET` has no safe default; the app refuses to boot with the placeholder value outside
  `ENV=local`. Password policy: `≥ 10` characters, verified server-side, and passwords are never logged.
- **Refresh tokens** are opaque random strings, stored **hashed** (SHA-256) with `revoked_at`, `expires_at`,
  and rotated on every `POST /auth/refresh`. Reuse of an already-rotated token revokes the whole token
  family — cheap defence against replay. Delivered as an `HttpOnly` cookie in the browser, or in the request
  body for CLI clients.
- **Password reset** reuses the same token table, single-use, 30-minute expiry. The endpoint always answers
  `202` regardless of whether the email exists (no account enumeration), and in `ENV=local` the reset token
  is returned/logged so the flow is testable without SMTP.
- **Login rate limiting** per `(IP, email)`: sliding window, uniform `429 too_many_attempts`. In memory in
  Phase 1 behind a small class, replaceable by Redis when the API scales horizontally.

### 2.5 Fiscal-year settings

`fiscal_year_start_month` is `1..12`, `fiscal_year_start_day` is `1..28`. Restricting the day to 28 means no
`Feb 29` edge case in every later date-range query — a small constraint that removes a whole class of Phase 4
bugs. `base_currency` is set at registration and is meant to be immutable once financial records exist
(Phase 2 turns that into `409`).

### 2.6 Client CRUD semantics (the parts the brief leaves open)

This is where most Phase 1 implementation time actually goes, so it is specified precisely:

| Question | Decision |
| :--- | :--- |
| Delete vs archive | **Soft delete** (`deleted_at` + `status = archived`). Deleting a client that has invoices (Phase 2) will be refused; hard-deleting a referenced row is a data-loss hazard. Lists hide soft-deleted rows by default; `?include_deleted=true` for the owner. |
| Unique client names? | No. Real freelancers have two "John Miller"s. Uniqueness, if wanted later, is on `(workspace_id, lower(email))` **only when email is present**. |
| Per-client currency | `default_currency` on the client, falling back to the workspace `base_currency`. Resolution happens **on read** (`effective_currency`), not as a denormalised column. |
| Payment terms | `payment_terms_days SMALLINT DEFAULT 15` (`0..365`); invoices derive `due_date = issue_date + terms` in Phase 2. |
| `PATCH` semantics | **JSON Merge Patch (RFC 7396)**: absent field = unchanged, explicit `null` = clear (nullable fields only). Unknown fields are **rejected** (`422`) so a typo cannot be silently ignored. `PUT` is deliberately not offered. |
| Listing | `GET /api/clients?q=&cursor=&limit=` — keyset pagination on `(created_at, id)`, so inserts during paging cannot duplicate or skip rows. `limit` capped at 100. Search over `name`, `email`, `tax_id` with `ILIKE`. |
| Tax ID | Free-form `VARCHAR(64)`, normalised (spaces, dots and dashes stripped, upper-cased). Country-specific validation (VIES) is a later provider concern. |
| Ownership check ordering | `404` **before** `403`: a client that belongs to another workspace must be indistinguishable from a non-existent one (no cross-tenant existence leak). |
| Audit trail | `audit_logs` is created in Phase 1 and written for client create/update/delete, workspace update, and auth events, because §3.7 of the brief requires it and retrofitting it loses history. |

---

## 3. Logical data model (Phase 1 subset, with future columns)

```
users 1───* auth_tokens  (refresh families + password reset)
  │
  └──* workspace_members *──1 workspaces *──1 clients
                                   │            └──* invoices (Phase 2)  ← client_id RESTRICT on delete
                                   ├──* invoices / expenses / receipts (Phases 2–3)
                                   └──* audit_logs
```

Phase 1 schema (PostgreSQL dialect; the SQLAlchemy models and Alembic revision implement exactly this):

```sql
CREATE TYPE workspace_role AS ENUM ('owner', 'accountant');
CREATE TYPE client_status  AS ENUM ('active', 'archived');
CREATE TYPE auth_token_kind AS ENUM ('refresh', 'password_reset');

CREATE TABLE users (
    id                UUID PRIMARY KEY,
    email             VARCHAR(320) NOT NULL UNIQUE,     -- normalised lower-case
    password_hash     TEXT   NOT NULL,                  -- argon2id$...
    full_name         VARCHAR(120) NOT NULL,
    email_verified_at TIMESTAMPTZ,
    last_login_at     TIMESTAMPTZ,
    is_active         BOOLEAN NOT NULL DEFAULT TRUE,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE workspaces (
    id                      UUID PRIMARY KEY,
    owner_id                UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    business_name           VARCHAR(200) NOT NULL,
    legal_name              VARCHAR(200),
    tax_id                  VARCHAR(64),
    address_line1           VARCHAR(200),
    address_line2           VARCHAR(200),
    city                    VARCHAR(100),
    postal_code             VARCHAR(20),
    country_code            CHAR(2),                    -- ISO 3166-1
    base_currency           CHAR(3) NOT NULL,           -- ISO 4217
    fiscal_year_start_month SMALLINT NOT NULL DEFAULT 1 CHECK (fiscal_year_start_month BETWEEN 1 AND 12),
    fiscal_year_start_day   SMALLINT NOT NULL DEFAULT 1 CHECK (fiscal_year_start_day BETWEEN 1 AND 28),
    iban                    VARCHAR(34),
    bank_name               VARCHAR(120),
    logo_url                TEXT,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE workspace_members (
    id           UUID PRIMARY KEY,
    workspace_id UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    user_id      UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    role         workspace_role NOT NULL,
    invited_by   UUID REFERENCES users(id),
    invited_at   TIMESTAMPTZ,
    expires_at   TIMESTAMPTZ,
    revoked_at   TIMESTAMPTZ,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (workspace_id, user_id)
);
-- one owner per workspace, enforced structurally
CREATE UNIQUE INDEX uq_workspace_single_owner
    ON workspace_members (workspace_id) WHERE role = 'owner' AND revoked_at IS NULL;

CREATE TABLE clients (
    id                 UUID PRIMARY KEY,
    workspace_id       UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    name               VARCHAR(200) NOT NULL,
    email              VARCHAR(320),
    tax_id             VARCHAR(64),
    contact_name       VARCHAR(120),
    phone              VARCHAR(40),
    address_line1      VARCHAR(200),
    address_line2      VARCHAR(200),
    city               VARCHAR(100),
    postal_code        VARCHAR(20),
    country_code       CHAR(2),
    default_currency   CHAR(3),                         -- NULL => workspace base_currency
    payment_terms_days SMALLINT NOT NULL DEFAULT 15 CHECK (payment_terms_days BETWEEN 0 AND 365),
    notes              TEXT,
    status             client_status NOT NULL DEFAULT 'active',
    deleted_at         TIMESTAMPTZ,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_clients_ws_active ON clients (workspace_id, created_at) WHERE deleted_at IS NULL;

CREATE TABLE auth_tokens (
    id         UUID PRIMARY KEY,
    user_id    UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    kind       auth_token_kind NOT NULL,
    token_hash CHAR(64) NOT NULL UNIQUE,                -- SHA-256 hex of the opaque token
    family_id  UUID,                                    -- refresh rotation family
    used_at    TIMESTAMPTZ,
    revoked_at TIMESTAMPTZ,
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_auth_tokens_user ON auth_tokens (user_id) WHERE revoked_at IS NULL;

CREATE TABLE audit_logs (
    id            BIGSERIAL PRIMARY KEY,
    workspace_id  UUID REFERENCES workspaces(id) ON DELETE CASCADE,
    actor_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    action        VARCHAR(60) NOT NULL,                 -- e.g. client.created
    entity_type   VARCHAR(40) NOT NULL,
    entity_id     UUID,
    details       TEXT,                                 -- JSON-encoded diff
    ip_address    VARCHAR(45),
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_audit_ws_created ON audit_logs (workspace_id, created_at DESC);
```

Tables that belong to later phases are **created by their phase's migration**, not now: `invoices`,
`invoice_items`, `recurring_schedules`, `expenses`, `receipts`, `exchange_rates`, and an invoice-number
sequence. Phase 1 only guarantees the shapes they attach to (UUID keys, `workspace_id`, `NUMERIC` money), so
Phase 2 is purely additive.

---

## 4. Authentication & session design

```
POST /api/auth/register ──► (user, workspace, owner membership) [1 tx] ──► tokens
POST /api/auth/login    ──► verify Argon2id (uniform error)            ──► tokens
POST /api/auth/refresh  ──► rotate: revoke presented token, issue new pair in the same family
POST /api/auth/logout   ──► revoke presented refresh token
POST /api/auth/password/forgot ──► 202 always; reset token logged locally / emailed later
POST /api/auth/password/reset  ──► single-use token, new hash, revokes every refresh token
GET  /api/auth/me       ──► { user, workspace, role }
```

| Token | Lifetime | Browser storage | Contents |
| :--- | :--- | :--- | :--- |
| Access (JWT HS256) | 15 min | memory in the SPA | `sub` (user id), `ws` (workspace id), `role`, `iat`, `exp`, `jti` |
| Refresh (opaque, 256-bit) | 30 days | `HttpOnly; Secure; SameSite=Lax` cookie (path `/api/auth`) | not readable by JS; only its hash is stored |

- The **workspace id and role ride in the access token**, so authorization needs no per-request join for
  membership. Trade-off: a revoked accountant keeps read access for up to 15 minutes — acceptable, and
  mitigated in Phase 5 by checking `jti` against a revocation list. The seam for that is
  `get_current_context`, which already re-validates the membership row on every request.
- Successful login re-hashes the password when Argon2 parameters have changed (`needs_rehash`), so cost
  increases roll out without a migration.

---

## 5. API contract — Phase 1

All errors share one envelope, so the frontend needs one handler:

```json
{ "error": { "code": "validation_error", "message": "Invalid request.",
            "details": [{ "field": "body.email", "message": "value is not a valid email address" }] } }
```

| Method & path | Auth | Role | Notes |
| :--- | :--- | :--- | :--- |
| `POST /api/auth/register` | – | – | `201`; creates user + workspace + owner membership. `409 email_taken`, `422 validation_error`. |
| `POST /api/auth/login` | – | – | `200` tokens; `401 invalid_credentials`; `429 too_many_attempts`. |
| `POST /api/auth/refresh` | cookie/body | – | `200` new access token; `401 invalid_refresh`. |
| `POST /api/auth/logout` | cookie/body | – | `204`. |
| `POST /api/auth/password/forgot` | – | – | `202` always (no enumeration). |
| `POST /api/auth/password/reset` | – | – | `204`; `400 invalid_or_expired_token`. |
| `GET /api/auth/me` | bearer | any member | `{ user, workspace, role }` — the SPA bootstrap call. |
| `GET /api/workspace` | bearer | any member | Full profile incl. banking details and fiscal year. |
| `PATCH /api/workspace` | bearer | owner | Merge patch; `403 read_only_role` for accountants. |
| `GET /api/clients` | bearer | any member | `q`, `cursor`, `limit`, `include_deleted` (owner only). |
| `POST /api/clients` | bearer | owner | `201`; `422` validation. |
| `GET /api/clients/{id}` | bearer | any member | `404` if the id is not in the caller's workspace. |
| `PATCH /api/clients/{id}` | bearer | owner | Merge patch; clearing a nullable field with `null` is allowed. |
| `DELETE /api/clients/{id}` | bearer | owner | Soft delete; `204`. Phase 2 adds `409 client_has_invoices`. |

Cross-cutting: CORS restricted to `ALLOWED_ORIGINS`, `X-Request-Id`-friendly headers, and a `/healthz`
endpoint for container health checks.

---

## 6. Authorization model (built now, completed in Phase 5)

```
request → authenticate (JWT) → load membership(ws, user) → require role
        → [method != GET/HEAD/OPTIONS] ⇒ reject if role != owner
        → handler, all queries scoped by ctx.workspace_id
```

Three rules that make the read-only guarantee real:

1. **Deny-by-default on writes.** The read-only rule is not a per-endpoint decision: any non-`GET` route
   under `/api` with an accountant caller is rejected by shared middleware. A future endpoint is therefore
   safe unless someone deliberately opts it out.
2. **Tenant scoping lives in the repository layer**, not in handlers: `ClientRepository.get()` always filters
   `workspace_id`. Handlers cannot forget it.
3. **`403` vs `404`.** Only after a resource is proven to be in the caller's workspace do we return `403`
   for a role problem; otherwise `404`.

---

## 7. Testing strategy for Phase 1 (what "done" means)

| Layer | What is asserted |
| :--- | :--- |
| Unit | Argon2 round-trip and policy; JWT encode/decode incl. expiry and tampered signature; token hashing; email/currency/tax-id normalisation; merge-patch behaviour (absent vs null). |
| API — auth | register → login → refresh → logout; duplicate email `409`; short password `422`; wrong password `401` whose body matches an unknown email up to the request id; refresh rotation; replay of a rotated refresh token invalidates the family; password reset happy path and single-use enforcement; login rate limiting. |
| API — tenancy | A second workspace cannot `GET`/`PATCH`/`DELETE` the first workspace's client (all `404`), and `GET /api/clients` never returns foreign rows. |
| API — clients | CRUD round-trip; soft-deleted row hidden, and `include_deleted` visible only to the owner; keyset pagination stable across inserts; merge patch clears nullable fields; unknown fields rejected. |
| API — RBAC | An accountant membership inserted directly in the DB gets `200` on `GET` and `403 read_only_role` on `POST`/`PATCH`/`DELETE` (the test exists in Phase 1 even though the invite flow is Phase 5). |
| Migration | `alembic upgrade head` → `downgrade base` → `upgrade head`, then the API is exercised against the **migrated** schema so ORM/migration drift (e.g. enum name vs value) cannot hide. |

A seed script (`python -m app.seed`) creates a demo freelancer, workspace and a set of clients with mixed
currencies so the clients screen is realistic from the first run.

---

## 8. Deliverables & file map (Phase 1)

```text
Phase 1 — Platform Foundation/    (i.e. Bodea Mihaela/Phase 1 — Platform Foundation)
├── README.md
├── setup-tools.ps1           portable Node + PostgreSQL downloader
├── db.ps1                    PostgreSQL lifecycle (init/start/stop/status)
├── dev.ps1                   API + web app together (start/stop/status)
├── backend/
│   ├── alembic.ini
│   ├── pyproject.toml
│   ├── Dockerfile
│   ├── migrations/            env.py, script.py.mako, versions/0001_phase1_foundation.py
│   ├── scripts/               create_dev_db.py, inspect_schema.py
│   ├── app/
│   │   ├── main.py            app factory, routers, request context, write guard
│   │   ├── config.py          pydantic-settings, refuses insecure defaults outside ENV=local
│   │   ├── db.py              engine/session, Base
│   │   ├── errors.py          ApiError + uniform error envelope + SQLAlchemy safety net
│   │   ├── middleware/        request id, client IP extraction
│   │   ├── models/            users, workspaces, members, clients, auth tokens, audit
│   │   ├── schemas/           auth, workspace, client, common (Page[T], merge-patch helpers)
│   │   ├── security/          passwords + JWT, dependencies (CurrentContext), rate limiter
│   │   ├── modules/
│   │   │   ├── auth/          register, login, refresh, logout, password reset, me
│   │   │   ├── workspace/     profile read/update
│   │   │   └── clients/       router, service, workspace-scoped repository
│   │   └── seed.py
│   └── tests/                 unit/, api/, test_migrations.py, conftest.py
├── frontend/
│   └── src/                   services/api.ts (typed client, refresh single-flight), hooks/,
│                              pages/, components/, styles/
├── docs/                      architecture.md, database-schema.md, api-spec.md,
│                              openapi.json, screenshots/, this file
├── docker-compose.yml
└── .env.example
```

The Phase 1 frontend consumes exactly the API contract in §5: login, registration, account bootstrap on
reload (refresh cookie), the workspace settings form, and the clients table with a create/edit drawer.

---

## 9. Risks, and what we do about them

| Risk | Impact | Mitigation in Phase 1 |
| :--- | :--- | :--- |
| Money as `float` slipping in through JSON | Off-by-cents totals, irreconcilable reports | `Decimal`-only schemas, `NUMERIC` columns, round-trip test, review rule for Phase 2 |
| Tenancy bug leaking another freelancer's clients | Data breach | Workspace id only from the token, tenant scoping in repositories, cross-tenant `404` tests |
| Duplicate workspaces on double-submitted registration | Support noise, confused books | `409 email_taken`; `Idempotency-Key` support is the Phase 2 follow-up |
| Soft delete forgotten in later queries | "Deleted" clients reappearing in invoice dropdowns | Default filter in the repository, not written per query |
| Timezone drift on business dates | `issue_date` vs `due_date` off by one | `timestamptz` for instants, `date` for business dates; profile timezone is a documented limitation |
| Toolchain gaps (no Docker/Node locally) | Phase 1 cannot be demoed end-to-end here | **Resolved**: portable Node + PostgreSQL in `.tools/`, `setup-tools.ps1` reproduces them, full stack verified in a headless browser. Docker remains the one untested path. |
| Browser token handling bugs (refresh loops, replay) | Users logged out at random, or the whole refresh family revoked | Refresh is single-flight in the SPA and covered by `frontend/src/services/api.test.ts`; no automatic retry loop on refresh failure |

---

## 10. Exit criteria for Phase 1

1. ✅ `alembic upgrade head` produces the schema above on PostgreSQL 17.12; downgrade is clean.
2. ✅ Register → login → `/auth/me` returns user, workspace and `role: "owner"`; refresh rotation works and
   replay revokes the family.
3. ✅ Workspace profile is readable by any member and writable only by the owner; fiscal-year and currency
   values validated.
4. ✅ Client CRUD passes all tests in §7, including cross-tenant isolation, soft delete and pagination.
5. ✅ Audit rows exist for client create/update/delete and workspace update.
6. ⚠️ `.env.example` documents every variable and `docs/` matches the implemented contract
   (`docs/openapi.json` regenerated from the app) — but `docker compose up` is **still unverified**: Docker is
   not installed here. The equivalent stack is verified via `db.ps1` + `dev.ps1` + headless-browser E2E.

**Not in Phase 1:** invoice tables/endpoints, expense/receipt tables, OCR, recurring jobs, exchange rates,
reports, accountant invite flow (the RBAC enforcement they rely on *is* built and tested).

---

## 11. Technical debt register (opened during Phase 1, deliberately not paid yet)

Each item is a decision *not* to do something now, with the trigger that forces it. This is what keeps
Phase 1 shippable without pretending it is finished.

| # | Item | Why deferred | Trigger to fix | Owner phase |
| :--- | :--- | :--- | :--- | :--- |
| 1 | In-memory login rate limiter and request-local service cache | Single worker in dev; Redis would be unused infrastructure | First multi-worker deployment | 5 |
| 2 | No `Idempotency-Key` handling on `POST /clients` and `/auth/register` | Registration is protected by the email UNIQUE index; duplicate clients are recoverable | Mobile/flaky-network clients, or Phase 2 invoice creation (which must *not* duplicate) | 2 |
| 3 | ~~Frontend not started~~ — **done**, but no component-level tests (only merge-patch and API-client tests) | Time; the E2E script covers the flows instead | Any UI regression that the E2E script does not assert | 2 |
| 4 | `CITEXT` for emails only on PostgreSQL | Model uses `String` + normalisation so SQLite tests behave identically | If case-insensitive search on email is needed beyond equality | 2 |
| 5 | Access-token revocation window (≤ 15 min) | Needs a `jti` denylist (Redis) or shorter TTL | Accountant revocation must be instant (compliance/audit requirement) | 5 |
| 6 | No email transport | `PasswordForgot` logs/returns the token in local/test only | First environment that must send real email (reset + invoice send) | 2 |
| 7 | Audit `details` stored as JSON `TEXT`, not `JSONB` | Portable across SQLite tests and PostgreSQL | Reports/analytics query inside audit payloads | 4 |
| 8 | No pagination on `audit_logs` endpoint (no endpoint yet) | Not in Phase 1 scope | Accountant activity view | 5 |
| 9 | Timezone for business dates not captured on the workspace | All Phase 1 dates are instants, not business dates | First `issue_date`/`due_date` column (Phase 2) | 2 |
| 10 | Soft-deleted clients are still visible to the owner only by flag | Matches "recover, don't resurrect" intent; full trash UI is noise | Owner asks for "restore client" | 2 |

---

## 12. Verification record (what was actually executed)

Everything below ran on this machine, against the real stack — not planned, executed.

| Check | Command | Result |
| :--- | :--- | :--- |
| Backend suite, SQLite | `pytest` | **50 passed** |
| Backend suite, PostgreSQL 17.12 | `$env:TEST_DATABASE_URL=…; pytest` | **50 passed** (one throwaway schema per test) |
| Migration round-trip on PostgreSQL | `alembic downgrade base; alembic upgrade head` | clean, both directions |
| Live schema inspection | `python scripts/inspect_schema.py` | CHECK constraints, partial unique owner index, `NUMERIC` all present |
| Seed, twice | `python -m app.seed` | idempotent; 10 clients in mixed currencies |
| Frontend unit tests | `vitest run` | **12 passed** |
| Frontend typecheck + bundle | `tsc --noEmit`, `vite build` | clean |
| Full-stack UI, headless Chrome | E2E script: sign in → create client → search → edit → save profile → session survives navigation → sign out | **all assertions passed** |

### Bugs this verification found (and fixed)

| # | Bug | How it surfaced | Why the existing tests missed it |
| :--- | :--- | :--- | :--- |
| 1 | Enums persisted by **name** (`OWNER`) while the migration's CHECK expects the **value** (`owner`) | Registering against migrated tables raised a CHECK violation | `metadata.create_all` on SQLite renders no CHECK constraint at all |
| 2 | `ALLOWED_ORIGINS=a,b` crashed the app at boot | `dev.ps1 start` never became ready | pydantic-settings JSON-decodes `list[str]` env vars *before* validators run; tests passed `Settings(...)` directly |
| 3 | Concurrent registration returned `500` instead of `409` | Code review of the unique-index path | Single-threaded tests never race |
| 4 | Workspace merge patch sent a payload when only whitespace changed | Frontend unit test | — (caught by the new test) |
| 5 | Drawer footer overlapped the last form fields; table actions overflowed the card | Reading the screenshots | No visual assertion existed |

Items 1 and 2 are the instructive ones: both are invisible to a SQLite-only, direct-construction test suite,
and both only appear when the app is booted the way a user boots it.

### Second verification pass (console + flow audit)

A console/network audit of the running UI surfaced five more defects, all now fixed:

| # | Bug | Symptom | Fix |
| :--- | :--- | :--- | :--- |
| 6 | Deleted client stayed in the list | `confirmDelete` marked the row `is_deleted` instead of removing it, contradicting the API which hides archived rows | `patchLocal(id, () => null)` unless **Include deleted** is on; covered by `frontend/src/hooks/clientsPatch.test.ts` |
| 7 | "Create client" was enabled with an empty name | `hasChanges` was `true` for every create drawer, so only browser `required` validation stood between the user and a 422 | `canSubmit` now requires a non-blank trimmed name |
| 8 | A 401 on every anonymous page load | The SPA probed `/auth/refresh` even when no session could exist, and the browser logs any 401 as a console error | API sets a non-HttpOnly `has_session` marker cookie; the SPA skips the probe when it is absent |
| 9 | `db.ps1 start` / `reset` hung forever | `Start-Process` with `-RedirectStandardOutput` keeps the launcher alive until the child exits — and a database server never exits | `logging_collector` writes to `.pgdata/log/`; the launcher starts detached with no redirection. `reset` now also restarts instead of leaving the database down |
| 10 | `db.ps1 start` printed a `SyntaxError` | A nested-quote here-string passed to `python -c` was mangled by PowerShell | The logic moved into `backend/scripts/create_dev_db.py` and is invoked as a file |
| 11 | `python -m app.seed` without `DATABASE_URL` died with a traceback | Silent fallback to SQLite, where the schema was never created | Clear message + exit code 2 pointing at `DATABASE_URL` and `alembic upgrade head` |
| 12 | `docs/screenshots/README.md` images 404'd | Paths pointed at `screenshots/clients.png` from *inside* that directory | Paths corrected; `scripts/check_doc_links.py` now fails on any broken relative link |

Current state after the fixes — same commands, all green:

| Check | Result |
| :--- | :--- |
| `pytest` SQLite / PostgreSQL 17 | **51 passed** / **51 passed** |
| `vitest` + `tsc --noEmit` + `vite build` | **15 passed**, clean, clean |
| Anonymous page load (headless Chrome) | 0 console errors, 0 failed requests |
| Full UI flow audit | 0 console errors, 0 page errors, 0 failed requests |
| Cold start from empty cluster: `db.ps1 reset` → `alembic upgrade` → `seed` → `dev.ps1 start` | ~12 s, no manual steps |

### Known limitations (unchanged by this work)

- `docker compose up` remains unverified — Docker is not installed here. `db.ps1` + `dev.ps1` provide the
  equivalent local stack.
- The portable PostgreSQL build has no client tools (`psql`); `db.ps1` and `scripts/create_dev_db.py` use
  `psycopg` instead.
- No email transport, in-memory rate limiter, and the 15-minute access-token revocation window — see §11.
