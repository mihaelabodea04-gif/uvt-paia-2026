# Invoicing & Expense Platform for Freelancers — Phase 2

Course project for *UVT — Programare asistată de Inteligența Artificială (SIA), 2026–2028*.

The assignment brief lives one level up, in
[`Invoicing and expense platform for freelancers`](../Invoicing%20and%20expense%20platform%20for%20freelancers).
This `Phase 2 - Core Invoicing & Expenses/` folder builds directly on Phase 1 with core invoicing, status transitions, PDF generation, and manual expense tracking.

## Quick start

From this folder (`Bodea Mihaela/Phase 2 - Core Invoicing & Expenses`), on Windows without Docker:

```powershell
.\db.ps1 init ; .\db.ps1 start         # local PostgreSQL 17 on 127.0.0.1:5544
cd backend
$env:DATABASE_URL = "postgresql+psycopg://ledger:ledger@127.0.0.1:5544/ledger"
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m app.seed   # demo account + 10 clients + 4 invoices + 5 expenses
cd ..
.\dev.ps1 start                        # API :8000 + web app :3000
```

`db.ps1` and `dev.ps1` automatically use `.tools/` in this folder if present, or fall back to
`../Phase 1 — Platform Foundation/.tools/`.

Open <http://127.0.0.1:3000> and sign in as **demo@freelancer.example / demo-password-2026**.
API docs: <http://127.0.0.1:8000/docs>.
Stop with `.\dev.ps1 stop`, and the database with `.\db.ps1 stop`.

## Phase 2 features

- **Invoices (`/api/invoices`, `/invoices`)**
  - Builder with client selection (auto-populates currency and due date from client payment terms), multiple line items (`description`, `quantity`, `unit_price`, `tax_rate`), percentage or fixed discounts, and notes.
  - Per-workspace atomic yearly invoice numbering (`INV-YYYY-NNNN` via `invoice_sequences`).
  - Lifecycle transitions: `draft` → `sent` → `paid` / `overdue` / `cancelled`, with edit/delete locked once issued.
  - Downloadable A4 PDF invoices (`GET /api/invoices/{id}/pdf`) rendered with `fpdf2`.
  - Guards completed from Phase 1: deleting a client with invoices returns `409 client_has_invoices`; changing `base_currency` once invoices exist returns `409 base_currency_locked`.
- **Manual Expenses (`/api/expenses`, `/expenses`)**
  - Create, edit, delete, and filter expenses by search query, category, deductibility, and date range.
  - Tracks vendor, category, expense date, currency, amount, tax/VAT paid, tax-deductible flag, and notes.
  - Summary KPIs for total expenses, deductible total, and input tax.
- **RBAC & Audit**
  - Accountants can read invoices, download invoice PDFs, and read expenses, while all write endpoints remain restricted to owners (`403 read_only_role`).
  - Audit trail records `invoice.*` and `expense.*` events.

## Status

| Phase | Scope | Status |
| :--- | :--- | :--- |
| **1 — Foundation & Auth** | project setup, database schema, authentication, workspace profile, client CRUD | **complete** |
| **2 — Core Invoicing & Expenses** | invoices, status transitions, PDF export, manual expenses | **complete** — backend + frontend, verified on PostgreSQL 17 |
| 3 — Automation & Intelligence | recurring scheduler, receipt upload, OCR review | planned |
| 4 — Multi-Currency & Tax Reporting | exchange rates, converted totals, tax summaries, exports | planned |
| 5 — Accountant Role & Testing | read-only RBAC, invite flow, E2E tests, deployment | planned (RBAC enforcement active) |
