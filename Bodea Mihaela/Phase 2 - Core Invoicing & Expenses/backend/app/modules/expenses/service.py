from __future__ import annotations

import base64
import binascii
import json
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models import AuditLog, Expense
from app.modules.expenses.repository import ExpenseRepository
from app.schemas.common import cleared_fields, unset_fields
from app.schemas.expense import ExpenseCreate, ExpenseOut, ExpensePatch, ExpenseSummaryOut

MAX_LIMIT = 100
DEFAULT_LIMIT = 25
CENT = Decimal("0.01")
NOT_NULLABLE = {"vendor", "category", "expense_date", "currency", "amount", "tax_amount", "is_deductible"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _q2(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _iso(value: datetime) -> str:
    return (value if value.tzinfo else value.replace(tzinfo=timezone.utc)).isoformat()


def encode_cursor(expense: Expense) -> str:
    raw = json.dumps(
        {
            "expense_date": expense.expense_date.isoformat(),
            "created_at": _iso(expense.created_at),
            "id": str(expense.id),
        }
    )
    return base64.urlsafe_b64encode(raw.encode()).decode()


def decode_cursor(cursor: str) -> tuple[date, datetime, uuid.UUID]:
    try:
        payload = json.loads(base64.urlsafe_b64decode(cursor.encode()).decode())
        return (
            date.fromisoformat(payload["expense_date"]),
            datetime.fromisoformat(payload["created_at"]),
            uuid.UUID(payload["id"]),
        )
    except (binascii.Error, ValueError, KeyError, TypeError) as exc:
        raise ApiError(422, "invalid_cursor", "Cursor is not valid.") from exc


class ExpenseService:
    def __init__(self, db: Session, workspace_id: uuid.UUID) -> None:
        self.db = db
        self.workspace_id = workspace_id
        self.repo = ExpenseRepository(db, workspace_id)

    # ------------------------------------------------------------------ #
    # Read
    # ------------------------------------------------------------------ #

    def list(
        self,
        *,
        q: str | None,
        category: str | None,
        is_deductible: bool | None,
        date_from: date | None,
        date_to: date | None,
        cursor: str | None,
        limit: int,
    ) -> tuple[list[ExpenseOut], str | None]:
        limit = max(1, min(limit, MAX_LIMIT))
        after = decode_cursor(cursor) if cursor else None
        rows = self.repo.list_page(
            search=q,
            category=category,
            is_deductible=is_deductible,
            date_from=date_from,
            date_to=date_to,
            after=after,
            limit=limit + 1,
        )
        has_more = len(rows) > limit
        page = rows[:limit]
        next_cursor = encode_cursor(page[-1]) if has_more and page else None
        return [self._out(exp) for exp in page], next_cursor

    def get(self, expense_id: uuid.UUID) -> ExpenseOut:
        exp = self.repo.get(expense_id)
        if exp is None:
            raise ApiError(404, "expense_not_found", "Expense not found.")
        return self._out(exp)

    def summary(self) -> ExpenseSummaryOut:
        ws = self.repo.get_workspace()
        expenses = self.repo.all_for_summary()
        total_base = Decimal("0.00")
        deductible_base = Decimal("0.00")
        tax_base = Decimal("0.00")
        deductible_count = 0

        for exp in expenses:
            if exp.is_deductible:
                deductible_count += 1
            base_amt = exp.base_currency_amount if exp.base_currency_amount is not None else (
                exp.amount if exp.currency == ws.base_currency else Decimal("0.00")
            )
            total_base += base_amt
            if exp.is_deductible:
                deductible_base += base_amt
            if exp.currency == ws.base_currency:
                tax_base += exp.tax_amount
            elif exp.exchange_rate is not None:
                tax_base += _q2(exp.tax_amount * exp.exchange_rate)

        return ExpenseSummaryOut(
            total_count=len(expenses),
            deductible_count=deductible_count,
            base_currency=ws.base_currency,
            total_base_amount=f"{_q2(total_base):.2f}",
            deductible_base_amount=f"{_q2(deductible_base):.2f}",
            total_base_tax=f"{_q2(tax_base):.2f}",
        )

    # ------------------------------------------------------------------ #
    # Write
    # ------------------------------------------------------------------ #

    def create(self, payload: ExpenseCreate, *, actor_id: uuid.UUID, ip: str | None) -> ExpenseOut:
        ws = self.repo.get_workspace()
        currency = payload.currency or ws.base_currency
        amount = _q2(payload.amount)
        tax_amount = _q2(payload.tax_amount)
        same_currency = currency == ws.base_currency

        now = _now()
        expense = Expense(
            workspace_id=self.workspace_id,
            vendor=payload.vendor,
            category=payload.category,
            expense_date=payload.expense_date,
            currency=currency,
            exchange_rate=Decimal("1.000000") if same_currency else None,
            amount=amount,
            tax_amount=tax_amount,
            base_currency_amount=amount if same_currency else None,
            is_deductible=payload.is_deductible,
            notes=payload.notes,
            created_at=now,
            updated_at=now,
        )
        self.repo.add(expense)
        self.db.flush()
        self._audit(
            actor_id=actor_id,
            action="expense.created",
            expense=expense,
            ip=ip,
            details={"vendor": expense.vendor, "amount": str(amount), "currency": currency},
        )
        self.db.commit()
        self.db.refresh(expense)
        return self._out(expense)

    def update(
        self, expense_id: uuid.UUID, payload: ExpensePatch, *, actor_id: uuid.UUID, ip: str | None
    ) -> ExpenseOut:
        exp = self.repo.get(expense_id)
        if exp is None:
            raise ApiError(404, "expense_not_found", "Expense not found.")

        data = payload.model_dump(exclude_unset=True)
        changed: dict[str, object] = {}

        for field in unset_fields(data):
            val = _q2(data[field]) if field in ("amount", "tax_amount") else data[field]
            if getattr(exp, field) != val:
                setattr(exp, field, val)
                changed[field] = val

        for field in cleared_fields(data):
            if field in NOT_NULLABLE:
                continue
            if getattr(exp, field) is not None:
                setattr(exp, field, None)
                changed[field] = None

        if exp.tax_amount > exp.amount:
            raise ApiError(
                422,
                "validation_error",
                "Invalid request.",
                [{"field": "body.tax_amount", "message": "tax_amount cannot exceed amount"}],
            )

        if "currency" in changed or "amount" in changed:
            ws = self.repo.get_workspace()
            if exp.currency == ws.base_currency:
                exp.exchange_rate = Decimal("1.000000")
                exp.base_currency_amount = exp.amount
            else:
                exp.exchange_rate = None
                exp.base_currency_amount = None

        if changed:
            exp.updated_at = _now()
            self._audit(actor_id=actor_id, action="expense.updated", expense=exp, ip=ip, details=changed)
            self.db.commit()
            self.db.refresh(exp)
        return self._out(exp)

    def delete(self, expense_id: uuid.UUID, *, actor_id: uuid.UUID, ip: str | None) -> None:
        exp = self.repo.get(expense_id)
        if exp is None:
            raise ApiError(404, "expense_not_found", "Expense not found.")
        self._audit(
            actor_id=actor_id,
            action="expense.deleted",
            expense=exp,
            ip=ip,
            details={"vendor": exp.vendor, "amount": str(exp.amount)},
        )
        self.repo.delete(exp)
        self.db.commit()

    # ------------------------------------------------------------------ #
    # Internals
    # ------------------------------------------------------------------ #

    def _audit(
        self,
        *,
        actor_id: uuid.UUID,
        action: str,
        expense: Expense,
        ip: str | None,
        details: dict | None = None,
    ) -> None:
        self.db.add(
            AuditLog(
                workspace_id=self.workspace_id,
                actor_user_id=actor_id,
                action=action,
                entity_type="expense",
                entity_id=expense.id,
                details=json.dumps(details, default=str) if details else None,
                ip_address=ip,
                created_at=_now(),
            )
        )

    def _out(self, exp: Expense) -> ExpenseOut:
        return ExpenseOut(
            id=str(exp.id),
            vendor=exp.vendor,
            category=exp.category,
            expense_date=exp.expense_date.isoformat(),
            currency=exp.currency,
            exchange_rate=f"{exp.exchange_rate:.6f}" if exp.exchange_rate is not None else None,
            amount=f"{exp.amount:.2f}",
            tax_amount=f"{exp.tax_amount:.2f}",
            base_currency_amount=(
                f"{exp.base_currency_amount:.2f}" if exp.base_currency_amount is not None else None
            ),
            is_deductible=exp.is_deductible,
            notes=exp.notes,
            receipt_id=str(exp.receipt_id) if exp.receipt_id is not None else None,
            created_at=_iso(exp.created_at),
            updated_at=_iso(exp.updated_at),
        )
