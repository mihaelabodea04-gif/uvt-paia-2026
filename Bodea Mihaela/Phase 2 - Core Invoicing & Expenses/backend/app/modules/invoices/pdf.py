from __future__ import annotations

import unicodedata
from decimal import Decimal

from fpdf import FPDF

from app.models import Client, Invoice, Workspace


def _safe_text(value: str | None) -> str:
    """Convert Unicode text to Latin-1 safe text for standard PDF core fonts."""
    if not value:
        return ""
    # Normalise diacritics (e.g. Timișoara -> Timisoara) so core Helvetica never fails.
    decomposed = unicodedata.normalize("NFKD", value)
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return stripped.encode("latin-1", errors="replace").decode("latin-1")


def _money(amount: Decimal, currency: str) -> str:
    return f"{amount:,.2f} {currency}"


def render_invoice_pdf(invoice: Invoice, workspace: Workspace, client: Client) -> bytes:
    """Render a clean, email-ready A4 invoice PDF."""
    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.add_page()

    # Header band
    pdf.set_fill_color(24, 34, 53)
    pdf.rect(0, 0, 210, 34, style="F")

    pdf.set_xy(14, 9)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(110, 9, _safe_text(workspace.business_name))

    pdf.set_xy(130, 9)
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(66, 9, "INVOICE", align="R")

    pdf.set_xy(14, 19)
    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(203, 213, 225)
    meta_parts = [p for p in [workspace.legal_name, workspace.tax_id and f"Tax ID: {workspace.tax_id}"] if p]
    pdf.cell(110, 6, _safe_text(" | ".join(meta_parts)))

    pdf.set_xy(130, 19)
    pdf.set_font("Helvetica", "B", 10.5)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(66, 6, _safe_text(invoice.invoice_number), align="R")

    # Seller & Buyer blocks
    y_top = 42
    pdf.set_text_color(30, 41, 59)

    # Left: From
    pdf.set_xy(14, y_top)
    pdf.set_font("Helvetica", "B", 9)
    pdf.set_text_color(100, 116, 139)
    pdf.cell(85, 5, "FROM", new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(15, 23, 42)
    pdf.set_font("Helvetica", "B", 10.5)
    pdf.set_x(14)
    pdf.cell(85, 5.5, _safe_text(workspace.legal_name or workspace.business_name), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9.5)
    for line in [
        workspace.address_line1,
        workspace.address_line2,
        ", ".join(p for p in [workspace.city, workspace.postal_code, workspace.country_code] if p) or None,
        f"Tax ID: {workspace.tax_id}" if workspace.tax_id else None,
    ]:
        if line:
            pdf.set_x(14)
            pdf.cell(85, 5, _safe_text(line), new_x="LMARGIN", new_y="NEXT")

    left_end = pdf.get_y()

    # Right: Bill To & Invoice Dates
    pdf.set_xy(112, y_top)
    pdf.set_font("Helvetica", "B", 9)
    pdf.set_text_color(100, 116, 139)
    pdf.cell(84, 5, "BILL TO", new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(15, 23, 42)
    pdf.set_font("Helvetica", "B", 10.5)
    pdf.set_x(112)
    pdf.cell(84, 5.5, _safe_text(client.name), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9.5)
    for line in [
        client.contact_name,
        client.email,
        client.address_line1,
        client.address_line2,
        ", ".join(p for p in [client.city, client.postal_code, client.country_code] if p) or None,
        f"Tax ID: {client.tax_id}" if client.tax_id else None,
    ]:
        if line:
            pdf.set_x(112)
            pdf.cell(84, 5, _safe_text(line), new_x="LMARGIN", new_y="NEXT")

    y_meta = max(left_end, pdf.get_y()) + 6

    # Metadata strip
    pdf.set_fill_color(248, 250, 252)
    pdf.set_draw_color(226, 232, 240)
    pdf.rect(14, y_meta, 182, 16, style="DF")

    cols = [
        ("STATUS", invoice.status.value.upper()),
        ("ISSUE DATE", invoice.issue_date.isoformat()),
        ("DUE DATE", invoice.due_date.isoformat()),
        ("CURRENCY", invoice.currency),
    ]
    for idx, (label, val) in enumerate(cols):
        x = 18 + idx * 45
        pdf.set_xy(x, y_meta + 2.5)
        pdf.set_font("Helvetica", "B", 8)
        pdf.set_text_color(100, 116, 139)
        pdf.cell(42, 4, label)
        pdf.set_xy(x, y_meta + 7.5)
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_text_color(15, 23, 42)
        pdf.cell(42, 5, _safe_text(val))

    # Line items table
    y_table = y_meta + 24
    pdf.set_xy(14, y_table)
    pdf.set_fill_color(241, 245, 249)
    pdf.set_text_color(51, 65, 85)
    pdf.set_font("Helvetica", "B", 9)

    widths = [82, 18, 28, 20, 34]
    headers = ["Description", "Qty", "Unit price", "Tax %", "Line total"]
    aligns = ["L", "R", "R", "R", "R"]
    for w, text_h, align in zip(widths, headers, aligns):
        pdf.cell(w, 8, text_h, border="TB", fill=True, align=align)
    pdf.ln()

    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(15, 23, 42)
    for item in invoice.items:
        pdf.set_x(14)
        desc = _safe_text(item.description)
        if len(desc) > 52:
            desc = desc[:49] + "..."
        row_vals = [
            desc,
            f"{item.quantity:.2f}",
            f"{item.unit_price:,.2f}",
            f"{item.tax_rate:.2f}%",
            _money(item.line_total, invoice.currency),
        ]
        for w, val, align in zip(widths, row_vals, aligns):
            pdf.cell(w, 8, val, border="B", align=align)
        pdf.ln()

    # Totals block
    pdf.ln(5)
    x_label = 122
    x_val = 156
    summary_rows: list[tuple[str, str, bool]] = [
        ("Subtotal", _money(invoice.subtotal, invoice.currency), False),
    ]
    if invoice.discount_total > Decimal("0.00"):
        summary_rows.append(("Discount", f"-{_money(invoice.discount_total, invoice.currency)}", False))
    summary_rows.append(("Tax", _money(invoice.tax_total, invoice.currency), False))
    summary_rows.append(("Total Due", _money(invoice.total, invoice.currency), True))

    for label, val, bold in summary_rows:
        pdf.set_x(x_label)
        if bold:
            pdf.set_font("Helvetica", "B", 11)
            pdf.set_text_color(15, 23, 42)
            pdf.cell(34, 8, label, border="T")
            pdf.cell(40, 8, val, border="T", align="R", new_x="LMARGIN", new_y="NEXT")
        else:
            pdf.set_font("Helvetica", "", 9.5)
            pdf.set_text_color(71, 85, 105)
            pdf.cell(34, 6.5, label)
            pdf.cell(40, 6.5, val, align="R", new_x="LMARGIN", new_y="NEXT")

    # Bank & notes footer
    if workspace.iban or workspace.bank_name or invoice.notes:
        pdf.ln(8)
        if workspace.iban or workspace.bank_name:
            pdf.set_x(14)
            pdf.set_font("Helvetica", "B", 9)
            pdf.set_text_color(100, 116, 139)
            pdf.cell(182, 5, "PAYMENT DETAILS", new_x="LMARGIN", new_y="NEXT")
            pdf.set_font("Helvetica", "", 9.5)
            pdf.set_text_color(15, 23, 42)
            if workspace.bank_name:
                pdf.set_x(14)
                pdf.cell(182, 5, _safe_text(f"Bank: {workspace.bank_name}"), new_x="LMARGIN", new_y="NEXT")
            if workspace.iban:
                pdf.set_x(14)
                pdf.cell(182, 5, _safe_text(f"IBAN: {workspace.iban}"), new_x="LMARGIN", new_y="NEXT")
        if invoice.notes:
            pdf.ln(3)
            pdf.set_x(14)
            pdf.set_font("Helvetica", "B", 9)
            pdf.set_text_color(100, 116, 139)
            pdf.cell(182, 5, "NOTES", new_x="LMARGIN", new_y="NEXT")
            pdf.set_x(14)
            pdf.set_font("Helvetica", "", 9.5)
            pdf.set_text_color(51, 65, 85)
            pdf.multi_cell(182, 5, _safe_text(invoice.notes))

    raw = pdf.output()
    return bytes(raw)
