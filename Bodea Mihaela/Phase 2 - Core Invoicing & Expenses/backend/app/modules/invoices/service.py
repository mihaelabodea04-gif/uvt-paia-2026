from __future__ import annotations

import base64
import binascii
import json
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models import AuditLog, DiscountType, Invoice, InvoiceItem, InvoiceStatus
from app.modules.invoices.pdf import render_invoice_pdf
from app.modules.invoices.repository import InvoiceRepository
from app.schemas.common import cleared_fields, unset_fields
from app.schemas.invoice import (
    InvoiceCreate,
    InvoiceItemIn,
    InvoiceItemOut,
    InvoiceOut,
    InvoicePatch,
    InvoiceSummaryOut,
)

MAX_LIMIT = 100
DEFAULT_LIMIT = 25
CENT = Decimal("0.01")
HUNDRED = Decimal("100")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _today() -> date:
    return _now().date()


def _q2(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    return (value if value.tzinfo else value.replace(tzinfo=timezone.utc)).isoformat()


def encode_cursor(invoice: Invoice) -> str:
    raw = json.dumps({"created_at": _iso(invoice.created_at), "id": str(invoice.id)})
    return base64.urlsafe_b64encode(raw.encode()).decode()


def decode_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
    try:
        payload = json.loads(base64.urlsafe_b64decode(cursor.encode()).decode())
        return datetime.fromisoformat(payload["created_at"]), uuid.UUID(payload["id"])
    except (binascii.Error, ValueError, KeyError, TypeError) as exc:
        raise ApiError(422, "invalid_cursor", "Cursor is not valid.") from exc


def _compute_amounts(
    items_in: list[InvoiceItemIn],
    discount_type: DiscountType,
    discount_value: Decimal,
) -> tuple[list[dict], Decimal, Decimal, Decimal, Decimal]:
    """Compute line items and invoice totals using Decimal rounding."""
    computed_items: list[dict] = []
    subtotal = Decimal("0.00")
    raw_tax_total = Decimal("0.00")

    for pos, item in enumerate(items_in, start=1):
        line_sub = _q2(item.quantity * item.unit_price)
        line_tax = _q2(line_sub * item.tax_rate / HUNDRED)
        line_total = _q2(line_sub + line_tax)
        subtotal += line_sub
        raw_tax_total += line_tax
        computed_items.append(
            {
                "position": pos,
                "description": item.description,
                "quantity": _q2(item.quantity),
                "unit_price": _q2(item.unit_price),
                "tax_rate": _q2(item.tax_rate),
                "line_subtotal": line_sub,
                "line_tax": line_tax,
                "line_total": line_total,
            }
        )

    subtotal = _q2(subtotal)
    d_val = _q2(discount_value) if discount_type != DiscountType.NONE else Decimal("0.00")
    if discount_type == DiscountType.PERCENT:
        discount_total = _q2(subtotal * d_val / HUNDRED)
    elif discount_type == DiscountType.FIXED:
        discount_total = min(d_val, subtotal)
    else:
        discount_total = Decimal("0.00")

    if discount_total > Decimal("0.00") and subtotal > Decimal("0.00"):
        taxable_ratio = (subtotal - discount_total) / subtotal
        tax_total = _q2(sum((_q2(row["line_tax"] * taxable_ratio) for row in computed_items), Decimal("0.00")))
    else:
        tax_total = _q2(raw_tax_total)

    total = _q2((subtotal - discount_total) + tax_total)
    return computed_items, subtotal, discount_total, tax_total, total


class InvoiceService:
    def __init__(self, db: Session, workspace_id: uuid.UUID) -> None:
        self.db = db
        self.workspace_id = workspace_id
        self.repo = InvoiceRepository(db, workspace_id)

    # ------------------------------------------------------------------ #
    # Read
    # ------------------------------------------------------------------ #

    def list(
        self,
        *,
        status: str | None,
        client_id: uuid.UUID | None,
        q: str | None,
        cursor: str | None,
        limit: int,
    ) -> tuple[list[InvoiceOut], str | None]:
        if status is not None:
            valid = {s.value for s in InvoiceStatus}
            if status not in valid:
                raise ApiError(422, "validation_error", f"Invalid invoice status '{status}'.")
        limit = max(1, min(limit, MAX_LIMIT))
        after = decode_cursor(cursor) if cursor else None
        today = _today()
        rows = self.repo.list_page(
            status=status,
            client_id=client_id,
            search=q,
            after=after,
            limit=limit + 1,
            today=today,
        )
        has_more = len(rows) > limit
        page = rows[:limit]
        next_cursor = encode_cursor(page[-1]) if has_more and page else None
        return [self._out(inv, today=today) for inv in page], next_cursor

    def get(self, invoice_id: uuid.UUID) -> InvoiceOut:
        inv = self.repo.get(invoice_id)
        if inv is None:
            raise ApiError(404, "invoice_not_found", "Invoice not found.")
        return self._out(inv, today=_today())

    def summary(self) -> InvoiceSummaryOut:
        ws = self.repo.get_workspace()
        today = _today()
        invoices = self.repo.all_for_summary()

        draft_count = sent_count = paid_count = overdue_count = cancelled_count = 0
        paid_base = outstanding_base = overdue_base = Decimal("0.00")

        for inv in invoices:
            effective_overdue = inv.status == InvoiceStatus.OVERDUE or (
                inv.status == InvoiceStatus.SENT and inv.due_date < today
            )
            base_val = inv.base_currency_total if inv.base_currency_total is not None else (
                inv.total if inv.currency == ws.base_currency else Decimal("0.00")
            )
            if inv.status == InvoiceStatus.DRAFT:
                draft_count += 1
            elif inv.status == InvoiceStatus.PAID:
                paid_count += 1
                paid_base += base_val
            elif inv.status == InvoiceStatus.CANCELLED:
                cancelled_count += 1
            elif effective_overdue:
                overdue_count += 1
                overdue_base += base_val
                outstanding_base += base_val
            elif inv.status == InvoiceStatus.SENT:
                sent_count += 1
                outstanding_base += base_val

        return InvoiceSummaryOut(
            total_count=len(invoices),
            draft_count=draft_count,
            sent_count=sent_count,
            paid_count=paid_count,
            overdue_count=overdue_count,
            cancelled_count=cancelled_count,
            base_currency=ws.base_currency,
            paid_base_total=f"{_q2(paid_base):.2f}",
            outstanding_base_total=f"{_q2(outstanding_base):.2f}",
            overdue_base_total=f"{_q2(overdue_base):.2f}",
        )

    def render_pdf(self, invoice_id: uuid.UUID) -> tuple[bytes, str]:
        inv = self.repo.get(invoice_id)
        if inv is None:
            raise ApiError(404, "invoice_not_found", "Invoice not found.")
        ws = self.repo.get_workspace()
        pdf_bytes = render_invoice_pdf(inv, ws, inv.client)
        return pdf_bytes, f"{inv.invoice_number}.pdf"

    # ------------------------------------------------------------------ #
    # Write
    # ------------------------------------------------------------------ #

    def create(self, payload: InvoiceCreate, *, actor_id: uuid.UUID, ip: str | None) -> InvoiceOut:
        client = self.repo.get_client(payload.client_id)
        if client is None:
            raise ApiError(404, "client_not_found", "Client not found.")

        ws = self.repo.get_workspace()
        issue_date = payload.issue_date or _today()
        due_date = payload.due_date or (issue_date + timedelta(days=client.payment_terms_days))
        if due_date < issue_date:
            raise ApiError(
                422,
                "validation_error",
                "Invalid request.",
                [{"field": "body.due_date", "message": "due_date cannot be before issue_date"}],
            )

        currency = payload.currency or client.default_currency or ws.base_currency
        d_type = DiscountType(payload.discount_type)
        items_data, subtotal, discount_total, tax_total, total = _compute_amounts(
            payload.items, d_type, payload.discount_value
        )

        same_currency = currency == ws.base_currency
        exchange_rate = Decimal("1.000000") if same_currency else None
        base_currency_total = total if same_currency else None

        now = _now()
        invoice_number = self.repo.next_invoice_number(issue_date.year)
        invoice_id = uuid.uuid4()
        invoice = Invoice(
            id=invoice_id,
            workspace_id=self.workspace_id,
            client_id=client.id,
            invoice_number=invoice_number,
            status=InvoiceStatus.DRAFT,
            issue_date=issue_date,
            due_date=due_date,
            currency=currency,
            exchange_rate=exchange_rate,
            subtotal=subtotal,
            discount_type=d_type,
            discount_value=_q2(payload.discount_value) if d_type != DiscountType.NONE else Decimal("0.00"),
            discount_total=discount_total,
            tax_total=tax_total,
            total=total,
            base_currency_total=base_currency_total,
            notes=payload.notes,
            pdf_url=f"/api/invoices/{invoice_id}/pdf",
            created_at=now,
            updated_at=now,
            items=[InvoiceItem(**row) for row in items_data],
        )
        self.repo.add(invoice)
        self.db.flush()
        self._audit(
            actor_id=actor_id,
            action="invoice.created",
            invoice=invoice,
            ip=ip,
            details={"invoice_number": invoice_number, "total": str(total), "currency": currency},
        )
        self.db.commit()
        refreshed = self.repo.get(invoice.id)
        assert refreshed is not None
        return self._out(refreshed, today=_today())

    def update(
        self, invoice_id: uuid.UUID, payload: InvoicePatch, *, actor_id: uuid.UUID, ip: str | None
    ) -> InvoiceOut:
        inv = self.repo.get(invoice_id)
        if inv is None:
            raise ApiError(404, "invoice_not_found", "Invoice not found.")
        if inv.status is not InvoiceStatus.DRAFT:
            raise ApiError(
                409,
                "invoice_not_editable",
                "Only draft invoices can be edited.",
            )

        data = payload.model_dump(exclude_unset=True)
        changed: dict[str, object] = {}

        if "client_id" in data and data["client_id"] is not None and data["client_id"] != inv.client_id:
            new_client = self.repo.get_client(data["client_id"])
            if new_client is None:
                raise ApiError(404, "client_not_found", "Client not found.")
            inv.client_id = new_client.id
            changed["client_id"] = str(new_client.id)

        for field in ("issue_date", "due_date", "currency"):
            if field in unset_fields(data) and getattr(inv, field) != data[field]:
                setattr(inv, field, data[field])
                changed[field] = str(data[field])

        if inv.due_date < inv.issue_date:
            raise ApiError(
                422,
                "validation_error",
                "Invalid request.",
                [{"field": "body.due_date", "message": "due_date cannot be before issue_date"}],
            )

        if "notes" in unset_fields(data) and inv.notes != data["notes"]:
            inv.notes = data["notes"]
            changed["notes"] = data["notes"]
        if "notes" in cleared_fields(data) and inv.notes is not None:
            inv.notes = None
            changed["notes"] = None

        recompute = False
        if "discount_type" in unset_fields(data):
            next_dt = DiscountType(data["discount_type"])
            if inv.discount_type != next_dt:
                inv.discount_type = next_dt
                changed["discount_type"] = next_dt.value
                recompute = True
        if "discount_value" in unset_fields(data):
            next_dv = _q2(data["discount_value"])
            if inv.discount_value != next_dv:
                inv.discount_value = next_dv
                changed["discount_value"] = str(next_dv)
                recompute = True
        if inv.discount_type == DiscountType.PERCENT and inv.discount_value > HUNDRED:
            raise ApiError(
                422,
                "validation_error",
                "Invalid request.",
                [{"field": "body.discount_value", "message": "percentage discount cannot exceed 100"}],
            )

        if payload.items is not None:
            items_src = payload.items
            recompute = True
            changed["items_count"] = len(payload.items)
        else:
            items_src = [
                InvoiceItemIn(
                    description=it.description,
                    quantity=it.quantity,
                    unit_price=it.unit_price,
                    tax_rate=it.tax_rate,
                )
                for it in inv.items
            ]

        if recompute or "currency" in changed:
            items_data, subtotal, discount_total, tax_total, total = _compute_amounts(
                items_src, inv.discount_type, inv.discount_value
            )
            if payload.items is not None:
                inv.items.clear()
                self.db.flush()
                for row in items_data:
                    inv.items.append(InvoiceItem(**row))
            inv.subtotal = subtotal
            inv.discount_value = _q2(inv.discount_value) if inv.discount_type != DiscountType.NONE else Decimal("0.00")
            inv.discount_total = discount_total
            inv.tax_total = tax_total
            inv.total = total

            ws = self.repo.get_workspace()
            if inv.currency == ws.base_currency:
                inv.exchange_rate = Decimal("1.000000")
                inv.base_currency_total = total
            else:
                inv.exchange_rate = None
                inv.base_currency_total = None

        if changed:
            inv.updated_at = _now()
            self._audit(actor_id=actor_id, action="invoice.updated", invoice=inv, ip=ip, details=changed)
            self.db.commit()
            inv = self.repo.get(inv.id)
            assert inv is not None
        return self._out(inv, today=_today())

    def delete(self, invoice_id: uuid.UUID, *, actor_id: uuid.UUID, ip: str | None) -> None:
        inv = self.repo.get(invoice_id)
        if inv is None:
            raise ApiError(404, "invoice_not_found", "Invoice not found.")
        if inv.status is not InvoiceStatus.DRAFT:
            raise ApiError(
                409,
                "invoice_not_deletable",
                "Only draft invoices can be deleted. Cancel issued invoices instead.",
            )
        self._audit(
            actor_id=actor_id,
            action="invoice.deleted",
            invoice=inv,
            ip=ip,
            details={"invoice_number": inv.invoice_number},
        )
        self.repo.delete(inv)
        self.db.commit()

    # ------------------------------------------------------------------ #
    # Status transitions
    # ------------------------------------------------------------------ #

    def send(self, invoice_id: uuid.UUID, *, actor_id: uuid.UUID, ip: str | None) -> InvoiceOut:
        inv = self._require(invoice_id)
        if inv.status is not InvoiceStatus.DRAFT:
            raise ApiError(409, "invalid_status_transition", "Only draft invoices can be sent.")
        now = _now()
        inv.status = InvoiceStatus.SENT
        inv.sent_at = now
        inv.updated_at = now
        self._audit(actor_id=actor_id, action="invoice.sent", invoice=inv, ip=ip)
        self.db.commit()
        return self._out(self._require(inv.id), today=_today())

    def mark_paid(self, invoice_id: uuid.UUID, *, actor_id: uuid.UUID, ip: str | None) -> InvoiceOut:
        inv = self._require(invoice_id)
        if inv.status not in (InvoiceStatus.SENT, InvoiceStatus.OVERDUE):
            raise ApiError(
                409,
                "invalid_status_transition",
                "Only sent or overdue invoices can be marked as paid.",
            )
        now = _now()
        inv.status = InvoiceStatus.PAID
        inv.paid_at = now
        inv.updated_at = now
        self._audit(actor_id=actor_id, action="invoice.paid", invoice=inv, ip=ip)
        self.db.commit()
        return self._out(self._require(inv.id), today=_today())

    def mark_overdue(self, invoice_id: uuid.UUID, *, actor_id: uuid.UUID, ip: str | None) -> InvoiceOut:
        inv = self._require(invoice_id)
        if inv.status is not InvoiceStatus.SENT:
            raise ApiError(
                409,
                "invalid_status_transition",
                "Only sent invoices can be marked as overdue.",
            )
        now = _now()
        inv.status = InvoiceStatus.OVERDUE
        inv.updated_at = now
        self._audit(actor_id=actor_id, action="invoice.overdue", invoice=inv, ip=ip)
        self.db.commit()
        return self._out(self._require(inv.id), today=_today())

    def cancel(self, invoice_id: uuid.UUID, *, actor_id: uuid.UUID, ip: str | None) -> InvoiceOut:
        inv = self._require(invoice_id)
        if inv.status in (InvoiceStatus.PAID, InvoiceStatus.CANCELLED):
            raise ApiError(
                409,
                "invalid_status_transition",
                f"Cannot cancel an invoice with status '{inv.status.value}'.",
            )
        now = _now()
        inv.status = InvoiceStatus.CANCELLED
        inv.cancelled_at = now
        inv.updated_at = now
        self._audit(actor_id=actor_id, action="invoice.cancelled", invoice=inv, ip=ip)
        self.db.commit()
        return self._out(self._require(inv.id), today=_today())

    # ------------------------------------------------------------------ #
    # Internals
    # ------------------------------------------------------------------ #

    def _require(self, invoice_id: uuid.UUID) -> Invoice:
        inv = self.repo.get(invoice_id)
        if inv is None:
            raise ApiError(404, "invoice_not_found", "Invoice not found.")
        return inv

    def _audit(
        self,
        *,
        actor_id: uuid.UUID,
        action: str,
        invoice: Invoice,
        ip: str | None,
        details: dict | None = None,
    ) -> None:
        self.db.add(
            AuditLog(
                workspace_id=self.workspace_id,
                actor_user_id=actor_id,
                action=action,
                entity_type="invoice",
                entity_id=invoice.id,
                details=json.dumps(details, default=str) if details else None,
                ip_address=ip,
                created_at=_now(),
            )
        )

    def _out(self, inv: Invoice, *, today: date) -> InvoiceOut:
        is_overdue = inv.status == InvoiceStatus.OVERDUE or (
            inv.status == InvoiceStatus.SENT and inv.due_date < today
        )
        return InvoiceOut(
            id=str(inv.id),
            client_id=str(inv.client_id),
            client_name=inv.client.name if inv.client else "",
            invoice_number=inv.invoice_number,
            status=inv.status.value,
            is_overdue=is_overdue,
            issue_date=inv.issue_date.isoformat(),
            due_date=inv.due_date.isoformat(),
            currency=inv.currency,
            exchange_rate=f"{inv.exchange_rate:.6f}" if inv.exchange_rate is not None else None,
            subtotal=f"{inv.subtotal:.2f}",
            discount_type=inv.discount_type.value,
            discount_value=f"{inv.discount_value:.2f}",
            discount_total=f"{inv.discount_total:.2f}",
            tax_total=f"{inv.tax_total:.2f}",
            total=f"{inv.total:.2f}",
            base_currency_total=f"{inv.base_currency_total:.2f}" if inv.base_currency_total is not None else None,
            notes=inv.notes,
            sent_at=_iso(inv.sent_at),
            paid_at=_iso(inv.paid_at),
            cancelled_at=_iso(inv.cancelled_at),
            pdf_url=inv.pdf_url or f"/api/invoices/{inv.id}/pdf",
            created_at=_iso(inv.created_at) or "",
            updated_at=_iso(inv.updated_at) or "",
            items=[
                InvoiceItemOut(
                    id=str(item.id),
                    position=item.position,
                    description=item.description,
                    quantity=f"{item.quantity:.2f}",
                    unit_price=f"{item.unit_price:.2f}",
                    tax_rate=f"{item.tax_rate:.2f}",
                    line_subtotal=f"{item.line_subtotal:.2f}",
                    line_tax=f"{item.line_tax:.2f}",
                    line_total=f"{item.line_total:.2f}",
                )
                for item in inv.items
            ],
        )
