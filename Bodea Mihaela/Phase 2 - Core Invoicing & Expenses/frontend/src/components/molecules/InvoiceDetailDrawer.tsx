import { useEffect, useState } from "react";
import { formatDate } from "../../hooks/useFormErrors";
import { api, ApiError } from "../../services/api";
import type { Invoice } from "../../services/types";

interface Props {
  invoice: Invoice;
  isOwner: boolean;
  onUpdated: (invoice: Invoice) => void;
  onEditDraft: (invoice: Invoice) => void;
  onClose: () => void;
}

export function InvoiceDetailDrawer({ invoice, isOwner, onUpdated, onEditDraft, onClose }: Props) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") onClose();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  async function runAction(action: () => Promise<Invoice>) {
    setBusy(true);
    setError(null);
    try {
      const updated = await action();
      onUpdated(updated);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Action failed.");
    } finally {
      setBusy(false);
    }
  }

  async function downloadPdf() {
    setBusy(true);
    setError(null);
    try {
      await api.downloadInvoicePdf(invoice.id, `${invoice.invoice_number}.pdf`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not download PDF.");
    } finally {
      setBusy(false);
    }
  }

  const displayStatus = invoice.is_overdue && invoice.status === "sent" ? "overdue" : invoice.status;

  return (
    <div className="drawer-backdrop" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <aside className="drawer drawer--wide" role="dialog" aria-modal="true" aria-labelledby="inv-detail-title">
        <header className="drawer__header">
          <div>
            <h2 id="inv-detail-title">
              {invoice.invoice_number}{" "}
              <span className={`badge badge--${displayStatus}`}>{displayStatus.toUpperCase()}</span>
            </h2>
            <p className="muted">Billed to {invoice.client_name}</p>
          </div>
          <button type="button" className="button button--icon" onClick={onClose} aria-label="Close">
            ×
          </button>
        </header>

        <div className="drawer__body">
          {error && (
            <p className="alert" role="alert">
              {error}
            </p>
          )}

          <div className="action-bar">
            <button type="button" className="button" onClick={downloadPdf} disabled={busy} data-testid="invoice-pdf">
              Download PDF
            </button>
            {isOwner && invoice.status === "draft" && (
              <>
                <button type="button" className="button" onClick={() => onEditDraft(invoice)} disabled={busy}>
                  Edit draft
                </button>
                <button
                  type="button"
                  className="button button--primary"
                  onClick={() => void runAction(() => api.sendInvoice(invoice.id))}
                  disabled={busy}
                  data-testid="invoice-send"
                >
                  Mark as sent
                </button>
              </>
            )}
            {isOwner && (invoice.status === "sent" || invoice.status === "overdue") && (
              <button
                type="button"
                className="button button--primary"
                onClick={() => void runAction(() => api.markInvoicePaid(invoice.id))}
                disabled={busy}
                data-testid="invoice-mark-paid"
              >
                Mark as paid
              </button>
            )}
            {isOwner && invoice.status === "sent" && (
              <button
                type="button"
                className="button"
                onClick={() => void runAction(() => api.markInvoiceOverdue(invoice.id))}
                disabled={busy}
              >
                Mark overdue
              </button>
            )}
            {isOwner && invoice.status !== "paid" && invoice.status !== "cancelled" && (
              <button
                type="button"
                className="button button--danger"
                onClick={() => void runAction(() => api.cancelInvoice(invoice.id))}
                disabled={busy}
              >
                Cancel invoice
              </button>
            )}
          </div>

          <div className="preview-card">
            <div className="preview-grid">
              <div>
                <div className="muted">Client</div>
                <strong>{invoice.client_name}</strong>
              </div>
              <div>
                <div className="muted">Currency</div>
                <strong>{invoice.currency}</strong>
              </div>
              <div>
                <div className="muted">Issue date</div>
                <strong>{formatDate(invoice.issue_date)}</strong>
              </div>
              <div>
                <div className="muted">Due date</div>
                <strong>{formatDate(invoice.due_date)}</strong>
              </div>
            </div>

            <div className="table-card" style={{ boxShadow: "none" }}>
              <table>
                <thead>
                  <tr>
                    <th scope="col">Description</th>
                    <th scope="col" className="num">Qty</th>
                    <th scope="col" className="num">Unit price</th>
                    <th scope="col" className="num">Tax</th>
                    <th scope="col" className="num">Total</th>
                  </tr>
                </thead>
                <tbody>
                  {invoice.items.map((item) => (
                    <tr key={item.id}>
                      <td>{item.description}</td>
                      <td className="num">{item.quantity}</td>
                      <td className="num">
                        {item.unit_price} {invoice.currency}
                      </td>
                      <td className="num">{item.tax_rate}%</td>
                      <td className="num">
                        <strong>
                          {item.line_total} {invoice.currency}
                        </strong>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="totals-box" style={{ marginBottom: 0 }}>
              <div className="totals-box__row">
                <span>Subtotal</span>
                <span>
                  {invoice.subtotal} {invoice.currency}
                </span>
              </div>
              {Number(invoice.discount_total) > 0 && (
                <div className="totals-box__row">
                  <span>Discount</span>
                  <span>
                    −{invoice.discount_total} {invoice.currency}
                  </span>
                </div>
              )}
              <div className="totals-box__row">
                <span>Tax</span>
                <span>
                  {invoice.tax_total} {invoice.currency}
                </span>
              </div>
              <div className="totals-box__row totals-box__row--total">
                <span>Total due</span>
                <span>
                  {invoice.total} {invoice.currency}
                </span>
              </div>
            </div>

            {invoice.notes && (
              <p className="muted" style={{ marginTop: "0.9rem" }}>
                <strong>Notes:</strong> {invoice.notes}
              </p>
            )}
          </div>
        </div>
      </aside>
    </div>
  );
}
