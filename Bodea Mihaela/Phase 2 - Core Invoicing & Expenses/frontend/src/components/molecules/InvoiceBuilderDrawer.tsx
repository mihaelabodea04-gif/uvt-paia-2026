import { useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";
import { addDaysIso, computeInvoicePreview } from "../../hooks/invoiceCalc";
import { blankToNull, COMMON_CURRENCIES, useFormErrors } from "../../hooks/useFormErrors";
import { api } from "../../services/api";
import type { Client, DiscountType, Invoice, InvoiceItemInput } from "../../services/types";

interface Props {
  invoice: Invoice | null;
  clients: Client[];
  workspaceCurrency: string;
  onSaved: (invoice: Invoice, created: boolean) => void;
  onClose: () => void;
}

function todayIso(): string {
  return new Date().toISOString().slice(0, 10);
}

function emptyItem(): InvoiceItemInput {
  return { description: "", quantity: "1", unit_price: "0.00", tax_rate: "19" };
}

export function InvoiceBuilderDrawer({ invoice, clients, workspaceCurrency, onSaved, onClose }: Props) {
  const isEdit = invoice !== null;
  const { fieldErrors, message, handle, clear } = useFormErrors();

  const [clientId, setClientId] = useState<string>(() => invoice?.client_id ?? clients[0]?.id ?? "");
  const [issueDate, setIssueDate] = useState<string>(() => invoice?.issue_date ?? todayIso());
  const [dueDate, setDueDate] = useState<string>(() => {
    if (invoice) return invoice.due_date;
    const first = clients[0];
    return addDaysIso(todayIso(), first?.payment_terms_days ?? 15);
  });
  const [currency, setCurrency] = useState<string>(
    () => invoice?.currency ?? clients[0]?.effective_currency ?? workspaceCurrency,
  );
  const [discountType, setDiscountType] = useState<DiscountType>(() => invoice?.discount_type ?? "none");
  const [discountValue, setDiscountValue] = useState<string>(() => invoice?.discount_value ?? "0.00");
  const [notes, setNotes] = useState<string>(() => invoice?.notes ?? "");
  const [items, setItems] = useState<InvoiceItemInput[]>(() =>
    invoice
      ? invoice.items.map((it) => ({
          description: it.description,
          quantity: it.quantity,
          unit_price: it.unit_price,
          tax_rate: it.tax_rate,
        }))
      : [emptyItem()],
  );
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") onClose();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  function onClientChange(nextClientId: string) {
    setClientId(nextClientId);
    if (!isEdit) {
      const selected = clients.find((c) => c.id === nextClientId);
      if (selected) {
        setCurrency(selected.effective_currency);
        setDueDate(addDaysIso(issueDate, selected.payment_terms_days));
      }
    }
  }

  function updateItem(index: number, field: keyof InvoiceItemInput, value: string) {
    setItems((curr) => curr.map((item, idx) => (idx === index ? { ...item, [field]: value } : item)));
  }

  function addItem() {
    setItems((curr) => [...curr, emptyItem()]);
  }

  function removeItem(index: number) {
    setItems((curr) => (curr.length > 1 ? curr.filter((_, idx) => idx !== index) : curr));
  }

  const preview = useMemo(
    () => computeInvoicePreview(items, discountType, discountValue),
    [items, discountType, discountValue],
  );

  const canSubmit =
    !busy &&
    clientId.length > 0 &&
    items.length > 0 &&
    items.every((it) => it.description.trim().length > 0 && Number(it.quantity) > 0 && Number(it.unit_price) >= 0);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    clear();
    setBusy(true);
    try {
      const cleanItems = items.map((it) => ({
        description: it.description.trim(),
        quantity: it.quantity,
        unit_price: it.unit_price,
        tax_rate: it.tax_rate || "0",
      }));
      if (isEdit && invoice) {
        const updated = await api.updateInvoice(invoice.id, {
          client_id: clientId,
          issue_date: issueDate,
          due_date: dueDate,
          currency,
          discount_type: discountType,
          discount_value: discountType === "none" ? "0.00" : discountValue || "0.00",
          notes: blankToNull(notes),
          items: cleanItems,
        });
        onSaved(updated, false);
      } else {
        const created = await api.createInvoice({
          client_id: clientId,
          issue_date: issueDate,
          due_date: dueDate,
          currency,
          discount_type: discountType,
          discount_value: discountType === "none" ? "0.00" : discountValue || "0.00",
          notes: blankToNull(notes),
          items: cleanItems,
        });
        onSaved(created, true);
      }
    } catch (error) {
      handle(error);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="drawer-backdrop" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <aside className="drawer drawer--wide" role="dialog" aria-modal="true" aria-labelledby="inv-builder-title">
        <header className="drawer__header">
          <div>
            <h2 id="inv-builder-title">{isEdit ? `Edit ${invoice.invoice_number}` : "New invoice"}</h2>
            <p className="muted">
              {isEdit ? "Draft invoices can be modified before sending." : "Invoice number is assigned automatically."}
            </p>
          </div>
          <button type="button" className="button button--icon" onClick={onClose} aria-label="Close">
            ×
          </button>
        </header>

        <form onSubmit={onSubmit} noValidate className="drawer__body">
          {message && (
            <p className="alert" role="alert" data-testid="invoice-form-error">
              {message}
            </p>
          )}
          {clients.length === 0 && (
            <p className="alert" role="alert">
              Add at least one client before creating an invoice.
            </p>
          )}

          <fieldset disabled={busy || clients.length === 0}>
            <legend>Client & dates</legend>
            <div className="field-row">
              <label className="field">
                <span>Client *</span>
                <select name="client_id" value={clientId} onChange={(e) => onClientChange(e.target.value)}>
                  {clients.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name} ({c.effective_currency})
                    </option>
                  ))}
                </select>
                {fieldErrors.client_id && <small className="field__error">{fieldErrors.client_id}</small>}
              </label>
              <label className="field">
                <span>Currency *</span>
                <select name="currency" value={currency} onChange={(e) => setCurrency(e.target.value)}>
                  {COMMON_CURRENCIES.map((code) => (
                    <option key={code} value={code}>
                      {code}
                    </option>
                  ))}
                </select>
                {fieldErrors.currency && <small className="field__error">{fieldErrors.currency}</small>}
              </label>
            </div>
            <div className="field-row">
              <label className="field">
                <span>Issue date *</span>
                <input
                  type="date"
                  name="issue_date"
                  value={issueDate}
                  onChange={(e) => setIssueDate(e.target.value)}
                />
                {fieldErrors.issue_date && <small className="field__error">{fieldErrors.issue_date}</small>}
              </label>
              <label className="field">
                <span>Due date *</span>
                <input type="date" name="due_date" value={dueDate} onChange={(e) => setDueDate(e.target.value)} />
                {fieldErrors.due_date && <small className="field__error">{fieldErrors.due_date}</small>}
              </label>
            </div>
          </fieldset>

          <fieldset disabled={busy || clients.length === 0}>
            <div className="line-item-header">
              <legend style={{ marginBottom: 0 }}>Line items</legend>
              <button type="button" className="button button--small" onClick={addItem}>
                + Add line
              </button>
            </div>
            <div className="line-items">
              {items.map((item, idx) => (
                <div className="line-item-row" key={idx}>
                  <label className="field">
                    <span>Description *</span>
                    <input
                      value={item.description}
                      placeholder="Service or deliverable"
                      onChange={(e) => updateItem(idx, "description", e.target.value)}
                    />
                  </label>
                  <label className="field">
                    <span>Qty</span>
                    <input
                      type="number"
                      step="0.01"
                      min="0.01"
                      value={item.quantity}
                      onChange={(e) => updateItem(idx, "quantity", e.target.value)}
                    />
                  </label>
                  <label className="field">
                    <span>Unit price</span>
                    <input
                      type="number"
                      step="0.01"
                      min="0"
                      value={item.unit_price}
                      onChange={(e) => updateItem(idx, "unit_price", e.target.value)}
                    />
                  </label>
                  <label className="field">
                    <span>Tax %</span>
                    <input
                      type="number"
                      step="0.01"
                      min="0"
                      max="100"
                      value={item.tax_rate}
                      onChange={(e) => updateItem(idx, "tax_rate", e.target.value)}
                    />
                  </label>
                  <button
                    type="button"
                    className="button button--small button--danger"
                    onClick={() => removeItem(idx)}
                    disabled={items.length <= 1}
                    title="Remove line"
                  >
                    ×
                  </button>
                </div>
              ))}
            </div>
          </fieldset>

          <fieldset disabled={busy || clients.length === 0}>
            <legend>Discount & notes</legend>
            <div className="field-row">
              <label className="field">
                <span>Discount</span>
                <select
                  name="discount_type"
                  value={discountType}
                  onChange={(e) => setDiscountType(e.target.value as DiscountType)}
                >
                  <option value="none">None</option>
                  <option value="percent">Percentage (%)</option>
                  <option value="fixed">Fixed amount ({currency})</option>
                </select>
              </label>
              {discountType !== "none" && (
                <label className="field">
                  <span>{discountType === "percent" ? "Discount %" : `Discount (${currency})`}</span>
                  <input
                    type="number"
                    step="0.01"
                    min="0"
                    max={discountType === "percent" ? 100 : undefined}
                    value={discountValue}
                    onChange={(e) => setDiscountValue(e.target.value)}
                  />
                </label>
              )}
            </div>

            <div className="totals-box">
              <div className="totals-box__row">
                <span>Subtotal</span>
                <span>
                  {preview.subtotal.toFixed(2)} {currency}
                </span>
              </div>
              {preview.discountTotal > 0 && (
                <div className="totals-box__row">
                  <span>Discount</span>
                  <span>
                    −{preview.discountTotal.toFixed(2)} {currency}
                  </span>
                </div>
              )}
              <div className="totals-box__row">
                <span>Tax</span>
                <span>
                  {preview.taxTotal.toFixed(2)} {currency}
                </span>
              </div>
              <div className="totals-box__row totals-box__row--total">
                <span>Total</span>
                <span>
                  {preview.total.toFixed(2)} {currency}
                </span>
              </div>
            </div>

            <label className="field">
              <span>Notes / payment instructions</span>
              <textarea
                rows={2}
                value={notes}
                placeholder="Thank you for your business…"
                onChange={(e) => setNotes(e.target.value)}
              />
            </label>
          </fieldset>

          <footer className="drawer__footer">
            <button type="button" className="button" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="button button--primary" disabled={!canSubmit} data-testid="invoice-save">
              {busy ? "Saving…" : isEdit ? "Save draft" : "Create draft"}
            </button>
          </footer>
        </form>
      </aside>
    </div>
  );
}
