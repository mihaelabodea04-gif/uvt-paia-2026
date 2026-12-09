from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.models import Expense, Workspace


class ExpenseRepository:
    """Tenant-scoped manual expense persistence."""

    def __init__(self, db: Session, workspace_id: uuid.UUID) -> None:
        self.db = db
        self.workspace_id = workspace_id

    def get(self, expense_id: uuid.UUID) -> Expense | None:
        return self.db.scalar(
            select(Expense).where(
                Expense.id == expense_id,
                Expense.workspace_id == self.workspace_id,
            )
        )

    def get_workspace(self) -> Workspace:
        ws = self.db.get(Workspace, self.workspace_id)
        assert ws is not None
        return ws

    def list_page(
        self,
        *,
        search: str | None,
        category: str | None,
        is_deductible: bool | None,
        date_from: date | None,
        date_to: date | None,
        after: tuple[date, datetime, uuid.UUID] | None,
        limit: int,
    ) -> list[Expense]:
        stmt = select(Expense).where(Expense.workspace_id == self.workspace_id)
        if search:
            pattern = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    Expense.vendor.ilike(pattern),
                    Expense.notes.ilike(pattern),
                    Expense.category.ilike(pattern),
                )
            )
        if category:
            stmt = stmt.where(Expense.category == category)
        if is_deductible is not None:
            stmt = stmt.where(Expense.is_deductible == is_deductible)
        if date_from is not None:
            stmt = stmt.where(Expense.expense_date >= date_from)
        if date_to is not None:
            stmt = stmt.where(Expense.expense_date <= date_to)
        if after is not None:
            after_date, after_created, after_id = after
            stmt = stmt.where(
                or_(
                    Expense.expense_date < after_date,
                    and_(Expense.expense_date == after_date, Expense.created_at < after_created),
                    and_(
                        Expense.expense_date == after_date,
                        Expense.created_at == after_created,
                        Expense.id < after_id,
                    ),
                )
            )
        stmt = stmt.order_by(
            Expense.expense_date.desc(), Expense.created_at.desc(), Expense.id.desc()
        ).limit(limit)
        return list(self.db.scalars(stmt).all())

    def all_for_summary(self) -> list[Expense]:
        return list(
            self.db.scalars(select(Expense).where(Expense.workspace_id == self.workspace_id)).all()
        )

    def add(self, expense: Expense) -> None:
        self.db.add(expense)

    def delete(self, expense: Expense) -> None:
        self.db.delete(expense)
