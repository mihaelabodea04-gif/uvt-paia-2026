# Invoicing & Expense Platform for Freelancers — Implementation

Course project for *UVT — Programare asistată de Inteligența Artificială (SIA), 2026–2028*.

The assignment brief lives one level up, in
[`Invoicing and expense platform for freelancers`](../Invoicing%20and%20expense%20platform%20for%20freelancers).
This `Phase 1 — Platform Foundation/` folder holds the actual implementation of that brief.

## Quick start

From this folder (`Bodea Mihaela/Phase 1 — Platform Foundation`), on Windows without Docker:

```powershell
.\setup-tools.ps1                      # once: portable Node.js + PostgreSQL 17 into .tools/ (checksum-verified)
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
cd ../frontend
& ..\.tools\node\npm.cmd install       # bypasses the .ps1 shim, which the execution policy blocks
cd ..

.\db.ps1 init ; .\db.ps1 start         # local PostgreSQL 17 on 127.0.0.1:5544
cd backend
$env:DATABASE_URL = "postgresql+psycopg://ledger:ledger@127.0.0.1:5544/ledger"
alembic upgrade head
python -m app.seed                     # demo account + 10 clients
cd ..
.\dev.ps1 start                        # API :8000 + web app :3000
```

`DATABASE_URL` is required for `alembic` and `app.seed`; the seed refuses to run without it rather
than silently touching a SQLite file. `dev.ps1` sets it for the API and the web app for you.

Open <http://127.0.0.1:3000> and sign in as **demo@freelancer.example / demo-password-2026**
(10 seeded clients in mixed currencies). API docs: <http://127.0.0.1:8000/docs>.
Stop with `.\dev.ps1 stop`, and the database with `.\db.ps1 stop`.

## Layout

```text
Bodea Mihaela/
├── Invoicing and expense platform for freelancers   # assignment brief (unchanged)
└── Phase 1 — Platform Foundation/                   # everything below is the implementation
    ├── README.md                                   # this file
    ├── setup-tools.ps1                             # download portable Node + PostgreSQL into .tools/
    ├── db.ps1                                      # local PostgreSQL lifecycle (init/start/stop/status)
    ├── dev.ps1                                     # API + web app together (start/stop/status)
    ├── docs/
    │   ├── phase1-foundation-auth-analysis.md      # Phase 1 technical analysis (design decisions)
    │   ├── architecture.md                         # system architecture
    │   ├── database-schema.md                      # schema reference
    │   ├── api-spec.md                             # REST contract
    │   ├── openapi.json                            # generated from the running app
    │   └── screenshots/                            # UI evidence of the Phase 1 screens
    ├── backend/                                    # FastAPI · SQLAlchemy · Alembic
    │   ├── alembic.ini
    │   ├── pyproject.toml
    │   ├── Dockerfile
    │   ├── migrations/                             # Alembic revisions
    │   ├── app/                                    # application code
    │   ├── scripts/                                # dev DB bootstrap + schema inspection
    │   └── tests/                                  # unit + API + migration tests
    ├── frontend/                                   # React + TypeScript + Vite
    │   ├── src/
    │   │   ├── components/                         # layout, guards, drawer (molecules)
    │   │   ├── pages/                              # login, register, clients, workspace settings
    │   │   ├── hooks/                              # useAuth, useClients, form helpers
    │   │   ├── services/                           # typed API client (token refresh, error envelope)
    │   │   └── styles/
    │   └── src/**/*.test.ts                        # vitest: merge-patch + API client behaviour
    ├── docker-compose.yml                          # PostgreSQL 17 + API (alternative to db.ps1)
    └── .env.example
```

## Status

| Phase | Scope | Status |
| :--- | :--- | :--- |
| **1 — Foundation & Auth** | project setup, database schema, authentication, workspace profile, client CRUD | **complete** — backend + frontend, verified on PostgreSQL 17 |
| 2 — Core Invoicing & Expenses | invoices, status transitions, PDF, manual expenses | not started |
| 3 — Automation & Intelligence | recurring scheduler, receipt upload, OCR review | not started |
| 4 — Multi-Currency & Tax Reporting | exchange rates, converted totals, tax summaries, exports | not started |
| 5 — Accountant Role & Testing | read-only RBAC, invite flow, E2E tests, deployment | not started (RBAC enforcement already built) |

## Stack

**Backend:** FastAPI · SQLAlchemy 2.0 · Alembic · PostgreSQL 17 (`NUMERIC` money) · Argon2id ·
JWT access token + rotating refresh tokens.
**Frontend:** React 18 · TypeScript · Vite · React Router · Vitest.

The reasoning behind each choice, and the environment constraints that drove them, are in
[`docs/phase1-foundation-auth-analysis.md`](docs/phase1-foundation-auth-analysis.md).

## Testing

```powershell
cd backend
pytest                                  # SQLite (fast, no services)
$env:TEST_DATABASE_URL = "postgresql+psycopg://ledger:ledger@127.0.0.1:5544/ledger"
pytest                                  # same suite against PostgreSQL 17, one throwaway schema per test

cd ../frontend
& ..\.tools\node\npm.cmd test          # vitest
& ..\.tools\node\npm.cmd run build      # tsc + production bundle
```

## Environment file

`app/config.py` looks for `.env` in the working directory and one level up, so both
`Phase 1 — Platform Foundation/.env` and `backend/.env` are picked up. Copy `.env.example` to `.env`;
outside `ENV=local` the app refuses to start with the placeholder `JWT_SECRET`.

## Phase 1 decisions at a glance

- **Workspace is the tenant boundary.** Every business row carries `workspace_id`, and it comes from the
  access token — never from a request parameter.
- **Roles exist from day one** (`owner`, `accountant`) even though only `owner` is created in Phase 1, so the
  read-only guarantee in Phase 5 needs no data migration. The guard is already enforced and tested.
- **Money is `NUMERIC`/`Decimal` end to end**, with the currency column shaped for the ISO-4217 validation
  that arrives with multi-currency in Phase 4.
- **Client delete is a soft delete**, and cross-tenant ids answer `404` rather than `403` (no existence leak).
- **Audit log is written from Phase 1** (client and workspace mutations), because the brief requires it and
  retrofitting it loses history.
- **Enums are stored by value** (`owner`, not `OWNER`) to match the migration's CHECK constraints; this is
  enforced by a test that runs against migrated tables.
- **The access token lives in memory; the refresh token is an `HttpOnly` cookie.** A page reload silently
  restores the session, and the frontend refreshes once (single-flight) on a 401 rather than looping.

## Verification performed

| Check | Result |
| :--- | :--- |
| `pytest` on SQLite (unit, config, auth, workspace, clients, RBAC, migrations) | **53 passed** |
| `pytest` on **PostgreSQL 17.12** (`TEST_DATABASE_URL`), one isolated schema per test | **53 passed** |
| `alembic upgrade head → downgrade base → upgrade head` on PostgreSQL | clean |
| Live PostgreSQL schema inspection (constraints, partial unique index, `NUMERIC`) | matches the design |
| Cold start from an empty cluster (`db.ps1 reset` → migrate → seed → `dev.ps1 start`) | ~12 s, no manual steps |
| Seed script, run twice against PostgreSQL | idempotent |
| Frontend `vitest` (merge-patch, row removal, API refresh/retry) | **15 passed** |
| Frontend `tsc --noEmit` and `vite build` | clean |
| Anonymous page load in headless Chrome | **0 console errors, 0 failed requests** |
| Full UI flow audit (sign in → create → delete → search → settings → sign out) | **0 console errors, 0 page errors, 0 failed requests** |
| Pagination with 46 clients: page 1 = 25, "Load more" appends the rest | no duplicates |
| Relative links in all documentation | all resolve (`scripts/check_doc_links.py`) |
| Screenshots reviewed for layout defects | two found and fixed (table overflow, drawer footer overlap) |

Bugs found and fixed by this verification (each is why the checks exist):

1. **Enums written by name** (`OWNER`) vs the migration's CHECK expecting `owner` — invisible on SQLite,
   fatal on PostgreSQL. Fixed with `values_callable`; covered by a test against migrated tables.
2. **`ALLOWED_ORIGINS` boot crash** — pydantic-settings JSON-decodes list env vars before validators run.
   Fixed with `NoDecode`; covered by `tests/unit/test_config.py`.
3. **Registration race** returned a 500 instead of `409` — now translated from the unique violation.
4. **Workspace merge patch** sent a patch when only surrounding whitespace changed.
5. **Drawer footer overlapped the last form fields**; **table actions overflowed the card**.
6. **Deleted clients stayed in the list** — the row was flagged instead of removed, contradicting the API.
7. **"Create client" enabled with an empty name** — only browser validation stood in the way of a 422.
8. **A 401 on every anonymous page load** — the SPA probed `/auth/refresh` with no session; now gated by
   a non-secret `has_session` marker cookie, so the console stays clean.
9. **`db.ps1 start`/`reset` hung forever** — `Start-Process` with output redirection waits for the child
   to exit, which a database server never does. PostgreSQL now logs via `logging_collector`.
10. **`db.ps1 start` printed a `SyntaxError`** — nested quotes in a here-string passed to `python -c`.
    The logic moved to `backend/scripts/create_dev_db.py`.
11. **`python -m app.seed` without `DATABASE_URL`** died with a traceback; it now explains what to set.
12. **Broken screenshot links** in `docs/screenshots/README.md`; `scripts/check_doc_links.py` guards this now.

## Known limitations

- Invoice, expense, receipt/OCR, report and accountant-invite features are Phases 2–5 (nav shows them as
  disabled, so the UI is honest about scope).
- No email transport yet: password reset logs the token in `local`/`test` only.
- The login rate limiter is in-process; running more than one API worker needs Redis first.
