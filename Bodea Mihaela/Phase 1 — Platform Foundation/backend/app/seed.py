"""The client must accept direct execution (python -m app.seed) and the installed console script."""
from __future__ import annotations

import sys
from pathlib import Path

if __package__ in (None, ""):  # running as a script: `python app/seed.py`
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import Client, ClientStatus, User, Workspace, WorkspaceMember, WorkspaceRole
from app.security.tokens import PasswordHasher, generate_opaque_token, hash_opaque_token
from app.config import get_settings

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


def seed(db: Session) -> tuple[User, Workspace]:
    existing = db.scalar(select(User).where(User.email == DEMO_EMAIL))
    if existing is not None:
        workspace = db.scalar(select(Workspace).where(Workspace.owner_id == existing.id))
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
    return user, workspace


def main() -> None:
    settings = get_settings()
    database_url = settings.database_url

    # Guard the most common mistake: running the seed without DATABASE_URL falls back to the SQLite
    # default, where the schema was never created. Fail with an instruction instead of "no such table".
    if database_url.startswith("sqlite"):
        print(
            "Refusing to seed a SQLite database.\n"
            "  Set DATABASE_URL to the PostgreSQL instance you migrated, e.g.\n"
            '    $env:DATABASE_URL = "postgresql+psycopg://ledger:ledger@127.0.0.1:5544/ledger"\n'
            "  then run: alembic upgrade head ; python -m app.seed",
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
            "  Has the schema been created? Run: alembic upgrade head",
            file=sys.stderr,
        )
        raise SystemExit(1) from exc

    print(f"Seeded demo account: {user.email} / password: {DEMO_PASSWORD}")
    print(f"Workspace: {workspace.business_name} ({workspace.id}) base currency {workspace.base_currency}")
    print(f"Clients: {len(DEMO_CLIENTS)}")


if __name__ == "__main__":
    main()
