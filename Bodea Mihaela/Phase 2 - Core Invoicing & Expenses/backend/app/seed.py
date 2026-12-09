"""Seed demo account, clients, invoices and expenses (idempotent)."""
from __future__ import annotations

import sys
from pathlib import Path

if __package__ in (None, ""):  # running as a script: `python app/seed.py`
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import SessionLocal
from app.models import (
    Client,
    ClientStatus,
    Expense,
    Invoice,
    User,
    Workspace,
    WorkspaceMember,
    WorkspaceRole,
)
from app.modules.expenses.service import ExpenseService
from app.modules.invoices.service import InvoiceService
from app.schemas.expense import ExpenseCreate
from app.schemas.invoice import InvoiceCreate, InvoiceItemIn
from app.security.tokens import PasswordHasher

DEMO_EMAIL = "demo@freelancer.example"
DEMO_PASSWORD = "demo-password-2026"

DEMO_CLIENTS = [
    ("Acme Consulting SRL", "billing@acme.example", "RO123456789", "RON", "Cluj-Napoca", "RO"),
    ("Nordwind GmbH", "rechnung@nordwind.de", "DE811234567", "EUR", "Hamburg", "DE"),
    ("Blue Harbor Ltd", "accounts@blueharbor.co.uk", "GB123456789", "GBP", "Bristol", "GB"),
    ("Studio Lumen", "hello@studiolumen.fr", None, "EUR", "Lyon", "FR"),
    ("Kestrel Analytics", "finance@kestrel.io", "US-98-7654321", "USD", "Austin", "US"),
    ("Varga Design Kft", "szamla@vargadesign.hu", "HU12345678", None, "Budapest", "HU"),
    ("Oslo Data AS", "faktura@oslomdata.no", "NO123456789", "NOK", "Oslo", "NO"),
    ("Praxis Digital", "contabilidad@praxis.es", "ESB12345678", "EUR", "Madrid", "ES"),
    ("Lakeside Media", "ap@lakesidemedia.ca", None, "CAD", "Toronto", "CA"),
    ("Atlas Ventures", "billing@atlasvc.com", None, "USD", "New York", "US"),
]


def _seed_phase2_records(db: Session, user: User, workspace: Workspace) -> None:
    today = datetime.now(timezone.utc).date()
    clients = list(
        db.scalars(
            select(Client)
            .where(Client.workspace_id == workspace.id, Client.deleted_at.is_(None))
            .order_by(Client.created_at.asc(), Client.name.asc())
        ).all()
    )
    if not clients:
        return

    if db.scalar(select(Invoice.id).where(Invoice.workspace_id == workspace.id).limit(1)) is None:
        inv_svc = InvoiceService(db, workspace.id)
        nordwind = next((c for c in clients if c.name == "Nordwind GmbH"), clients[0])
        lumen = next((c for c in clients if c.name == "Studio Lumen"), clients[0])
        praxis = next((c for c in clients if c.name == "Praxis Digital"), clients[0])
        acme = next((c for c in clients if c.name == "Acme Consulting SRL"), clients[0])

        inv_paid = inv_svc.create(
            InvoiceCreate(
                client_id=nordwind.id,
                issue_date=today - timedelta(days=35),
                due_date=today - timedelta(days=5),
                currency="EUR",
                notes="Thank you for your business. Payment received via SEPA transfer.",
                items=[
                    InvoiceItemIn(
                        description="Architecture & backend API sprint",
                        quantity=Decimal("40.00"),
                        unit_price=Decimal("85.00"),
                        tax_rate=Decimal("19.00"),
                    ),
                    InvoiceItemIn(
                        description="PostgreSQL schema review",
                        quantity=Decimal("8.00"),
                        unit_price=Decimal("95.00"),
                        tax_rate=Decimal("19.00"),
                    ),
                ],
            ),
            actor_id=user.id,
            ip=None,
        )
        inv_svc.send(inv_paid.id if isinstance(inv_paid.id, type(user.id)) else _uuid(inv_paid.id), actor_id=user.id, ip=None)
        inv_svc.mark_paid(_uuid(inv_paid.id), actor_id=user.id, ip=None)

        inv_overdue = inv_svc.create(
            InvoiceCreate(
                client_id=lumen.id,
                issue_date=today - timedelta(days=25),
                due_date=today - timedelta(days=10),
                currency="EUR",
                discount_type="percent",
                discount_value=Decimal("5.00"),
                notes="Please reference invoice number on wire transfer.",
                items=[
                    InvoiceItemIn(
                        description="Design system & React dashboard",
                        quantity=Decimal("24.00"),
                        unit_price=Decimal("75.00"),
                        tax_rate=Decimal("19.00"),
                    ),
                ],
            ),
            actor_id=user.id,
            ip=None,
        )
        inv_svc.send(_uuid(inv_overdue.id), actor_id=user.id, ip=None)
        inv_svc.mark_overdue(_uuid(inv_overdue.id), actor_id=user.id, ip=None)

        inv_sent = inv_svc.create(
            InvoiceCreate(
                client_id=praxis.id,
                issue_date=today - timedelta(days=3),
                due_date=today + timedelta(days=12),
                currency="EUR",
                notes="Net 15 days payment terms.",
                items=[
                    InvoiceItemIn(
                        description="Monthly engineering retainer",
                        quantity=Decimal("1.00"),
                        unit_price=Decimal("2200.00"),
                        tax_rate=Decimal("19.00"),
                    ),
                ],
            ),
            actor_id=user.id,
            ip=None,
        )
        inv_svc.send(_uuid(inv_sent.id), actor_id=user.id, ip=None)

        inv_svc.create(
            InvoiceCreate(
                client_id=acme.id,
                issue_date=today,
                due_date=today + timedelta(days=30),
                currency="RON",
                notes="Draft invoice awaiting final hours confirmation.",
                items=[
                    InvoiceItemIn(
                        description="Consulting workshop",
                        quantity=Decimal("6.00"),
                        unit_price=Decimal("350.00"),
                        tax_rate=Decimal("19.00"),
                    ),
                ],
            ),
            actor_id=user.id,
            ip=None,
        )

    if db.scalar(select(Expense.id).where(Expense.workspace_id == workspace.id).limit(1)) is None:
        exp_svc = ExpenseService(db, workspace.id)
        demo_expenses = [
            ExpenseCreate(
                vendor="JetBrains s.r.o.",
                category="Software",
                expense_date=today - timedelta(days=20),
                currency="EUR",
                amount=Decimal("249.00"),
                tax_amount=Decimal("39.76"),
                is_deductible=True,
                notes="Annual IDE subscription",
            ),
            ExpenseCreate(
                vendor="Hetzner Online GmbH",
                category="Software",
                expense_date=today - timedelta(days=12),
                currency="EUR",
                amount=Decimal("42.84"),
                tax_amount=Decimal("6.84"),
                is_deductible=True,
                notes="Cloud server hosting",
            ),
            ExpenseCreate(
                vendor="CFR Calatori",
                category="Travel",
                expense_date=today - timedelta(days=8),
                currency="EUR",
                amount=Decimal("68.00"),
                tax_amount=Decimal("10.86"),
                is_deductible=True,
                notes="Client on-site meeting Cluj-Napoca",
            ),
            ExpenseCreate(
                vendor="Altex",
                category="Hardware & Equipment",
                expense_date=today - timedelta(days=5),
                currency="EUR",
                amount=Decimal("189.99"),
                tax_amount=Decimal("30.33"),
                is_deductible=True,
                notes="USB-C dock and mechanical keyboard",
            ),
            ExpenseCreate(
                vendor="Coffee & Bistro",
                category="Meals & Entertainment",
                expense_date=today - timedelta(days=2),
                currency="EUR",
                amount=Decimal("24.50"),
                tax_amount=Decimal("2.02"),
                is_deductible=False,
                notes="Working lunch",
            ),
        ]
        for exp in demo_expenses:
            exp_svc.create(exp, actor_id=user.id, ip=None)


def _uuid(value: str):
    import uuid

    return uuid.UUID(value)


def seed(db: Session) -> tuple[User, Workspace]:
    existing = db.scalar(select(User).where(User.email == DEMO_EMAIL))
    if existing is not None:
        workspace = db.scalar(select(Workspace).where(Workspace.owner_id == existing.id))
        assert workspace is not None
        _seed_phase2_records(db, existing, workspace)
        return existing, workspace

    settings = get_settings()
    hasher = PasswordHasher(settings)
    now = datetime.now(timezone.utc)

    user = User(
        email=DEMO_EMAIL,
        password_hash=hasher.hash(DEMO_PASSWORD),
        full_name="Demo Freelancer",
        created_at=now,
        updated_at=now,
    )
    db.add(user)
    db.flush()

    workspace = Workspace(
        owner_id=user.id,
        business_name="Demo Freelance Studio",
        legal_name="Demo Freelance Studio SRL",
        tax_id="RO12345678",
        address_line1="Str. Example 1",
        city="Timișoara",
        postal_code="300001",
        country_code="RO",
        base_currency="EUR",
        fiscal_year_start_month=1,
        fiscal_year_start_day=1,
        iban="RO49AAAA1B31007593840000",
        bank_name="Demo Bank",
        created_at=now,
        updated_at=now,
    )
    db.add(workspace)
    db.flush()

    db.add(
        WorkspaceMember(
            workspace_id=workspace.id, user_id=user.id, role=WorkspaceRole.OWNER, created_at=now
        )
    )

    for index, (name, email, tax_id, currency, city, country) in enumerate(DEMO_CLIENTS):
        db.add(
            Client(
                workspace_id=workspace.id,
                name=name,
                email=email,
                tax_id=tax_id,
                city=city,
                country_code=country,
                default_currency=currency,
                payment_terms_days=[7, 14, 15, 30, 45, 60][index % 6],
                status=ClientStatus.ACTIVE,
                created_at=now,
                updated_at=now,
            )
        )

    db.commit()
    _seed_phase2_records(db, user, workspace)
    return user, workspace


def main() -> None:
    settings = get_settings()
    database_url = settings.database_url

    if database_url.startswith("sqlite"):
        print(
            "Refusing to seed a SQLite database.\n"
            "  Set DATABASE_URL to the PostgreSQL instance you migrated, e.g.\n"
            '    $env:DATABASE_URL = "postgresql+psycopg://ledger:ledger@127.0.0.1:5544/ledger"\n'
            "  then run: python -m alembic upgrade head ; python -m app.seed",
            file=sys.stderr,
        )
        raise SystemExit(2)

    from sqlalchemy.exc import OperationalError, ProgrammingError

    try:
        with SessionLocal() as db:
            user, workspace = seed(db)
    except (OperationalError, ProgrammingError) as exc:
        print(
            f"Database error while seeding: {exc.orig}\n"
            "  Has the schema been created? Run: python -m alembic upgrade head",
            file=sys.stderr,
        )
        raise SystemExit(1) from exc

    print(f"Seeded demo account: {user.email} / password: {DEMO_PASSWORD}")
    print(f"Workspace: {workspace.business_name} ({workspace.id}) base currency {workspace.base_currency}")
    print(f"Clients: {len(DEMO_CLIENTS)} | Invoices: 4 | Expenses: 5")


if __name__ == "__main__":
    main()
