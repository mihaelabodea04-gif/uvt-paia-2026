# Database schema — Phase 1

Implemented by `backend/migrations/versions/0001_phase1_foundation.py` and mirrored by
`backend/app/models/entities.py`. The model file is the source of truth for types; this page explains
**why** each column exists and what will be added in later phases.

## Tables

### `users`

| Column | Type | Notes |
| :--- | :--- | :--- |
| `id` | `UUID` PK | application-generated (`uuid4`), so ids exist before commit |
| `email` | `VARCHAR(320)` UNIQUE | normalised to lower-case in the schema layer; identity for login |
| `password_hash` | `TEXT` | Argon2id PHC string (`$argon2id$v=19$...`), algorithm id embedded |
| `full_name` | `VARCHAR(120)` | display name |
| `email_verified_at` | `TIMESTAMPTZ NULL` | reserved: verification is not part of Phase 1 |
| `last_login_at` | `TIMESTAMPTZ NULL` | set on successful login |
| `is_active` | `BOOLEAN` | soft account disable; inactive users cannot authenticate |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | server defaults, `updated_at` maintained by the ORM |

### `workspaces`

One per freelancer business. `owner_id` is `ON DELETE RESTRICT` — deleting a user must never silently
orphan books.

| Column | Type | Notes |
| :--- | :--- | :--- |
| `base_currency` | `VARCHAR(3)` | ISO-4217, the reporting currency for Phases 4–5 |
| `fiscal_year_start_month` | `SMALLINT` | `CHECK 1..12` |
| `fiscal_year_start_day` | `SMALLINT` | `CHECK 1..28` — no `Feb 29` edge case in date ranges |
| `iban`, `bank_name`, `logo_url` | nullable | printed on invoice PDFs in Phase 2 |
| address fields, `tax_id`, `legal_name` | nullable | billing identity |

### `workspace_members`

Join table **and** the authorization record.

| Column | Type | Notes |
| :--- | :--- | :--- |
| `role` | `VARCHAR(20)` | `CHECK IN ('owner','accountant')`; stored as the enum *value* |
| `invited_by`, `invited_at`, `expires_at` | nullable | used by the Phase 5 invite flow |
| `revoked_at` | nullable | revocation is a timestamp, not a row delete, so history survives |

Constraints: `UNIQUE (workspace_id, user_id)`, and a **partial unique index** on `workspace_id` where
`role = 'owner' AND revoked_at IS NULL` — a workspace can never end up with two active owners.

### `clients`

| Column | Type | Notes |
| :--- | :--- | :--- |
| `default_currency` | `VARCHAR(3) NULL` | `NULL` means "inherit workspace base currency"; resolved on read as `effective_currency` |
| `payment_terms_days` | `SMALLINT` | `CHECK 0..365`, default 15; Phase 2 derives `due_date` |
| `status` | `VARCHAR(20)` | `active` / `archived` |
| `deleted_at` | `TIMESTAMPTZ NULL` | soft delete; lists filter it out by default |
| `tax_id` | `VARCHAR(64)` | normalised (no spaces/dots/dashes, upper-case) |

Indexes: `ix_clients_workspace (workspace_id)` and a partial `ix_clients_ws_active
(workspace_id, created_at) WHERE deleted_at IS NULL`, which is the exact shape of the default list query
and its keyset cursor.

### `auth_tokens`

One table for both refresh tokens and password-reset tokens (`kind` discriminator).

| Column | Type | Notes |
| :--- | :--- | :--- |
| `token_hash` | `CHAR(64)` UNIQUE | SHA-256 of a 256-bit opaque token; raw tokens are never stored |
| `family_id` | `UUID NULL` | refresh rotation family; replay of a rotated token revokes the family |
| `used_at` | nullable | single-use enforcement for password reset |
| `revoked_at`, `expires_at` | | revocation and TTL |

### `audit_logs`

Append-only trail required by §3.7 of the brief.

| Column | Type | Notes |
| :--- | :--- | :--- |
| `action` | `VARCHAR(60)` | `client.created`, `client.updated`, `client.deleted`, `workspace.created`, `workspace.updated`, `auth.login`, `auth.password_reset` |
| `entity_type` / `entity_id` | | what was touched |
| `details` | `TEXT` (JSON) | diff of changed fields, JSON-encoded |
| `ip_address` | `VARCHAR(45)` | IPv6-capable |
| `actor_user_id` | `ON DELETE SET NULL` | history survives account deletion |

Index: `(workspace_id, created_at)` for the "recent activity" view.

## Enum storage rule

Enum columns store the **value** (`owner`, `active`, `refresh`), never the Python member name. This is
enforced by `app/models/entities.py::enum_column(values_callable=...)` and covered by
`tests/test_migrations.py`, which asserts the stored strings against the migration's CHECK constraints.
Without `values_callable`, SQLAlchemy writes `OWNER` and every CHECK constraint fails at runtime — a bug
that only appears when the schema comes from migrations rather than `metadata.create_all`.

## Relationships

```
users 1 ──* workspace_members *── 1 workspaces 1 ──* clients
users 1 ──* auth_tokens
users 1 ──* workspaces (owner_id, RESTRICT)
users 1 ──* audit_logs (actor, SET NULL)
workspaces 1 ──* audit_logs
```

## Phase 2 tables (`0002_phase2_invoicing_expenses`)

- **`invoice_sequences`**: `(workspace_id, year)` composite PK, `last_number` (`INTEGER`) — atomic yearly counter for `INV-YYYY-NNNN`.
- **`invoices`**: `id`, `workspace_id`, `client_id` (`ON DELETE RESTRICT`), `invoice_number`, `status` (`draft|sent|paid|overdue|cancelled`), `issue_date`, `due_date`, `currency`, `exchange_rate`, `subtotal`, `discount_type`, `discount_value`, `discount_total`, `tax_total`, `total`, `base_currency_total`, `notes`, `sent_at`, `paid_at`, `cancelled_at`, `pdf_url`.
- **`invoice_items`**: `id`, `invoice_id` (`ON DELETE CASCADE`), `position`, `description`, `quantity`, `unit_price`, `tax_rate`, `line_subtotal`, `line_tax`, `line_total`.
- **`expenses`**: `id`, `workspace_id`, `vendor`, `category`, `expense_date`, `currency`, `exchange_rate`, `amount`, `tax_amount`, `base_currency_amount`, `is_deductible`, `notes`, `receipt_id`.

## Reserved for later phases (not created yet)

`recurring_schedules`, `receipts`, and `exchange_rates` are added in Phases 3–4.
