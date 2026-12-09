import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { blankToNull, COMMON_CURRENCIES, useFormErrors } from "../../hooks/useFormErrors";
import { api } from "../../services/api";
import { EXPENSE_CATEGORIES, type Expense, type ExpenseInput } from "../../services/types";

interface Props {
  expense: Expense | null;
  workspaceCurrency: string;
  readOnlyReason: string | null;
  onSaved: (expense: Expense, created: boolean) => void;
  onClose: () => void;
}

function todayIso(): string {
  return new Date().toISOString().slice(0, 10);
}

interface FormState {
  vendor: string;
  category: string;
  expense_date: string;
  currency: string;
  amount: string;
  tax_amount: string;
  is_deductible: boolean;
  notes: string;
}

function toForm(expense: Expense | null, workspaceCurrency: string): FormState {
  return {
    vendor: expense?.vendor ?? "",
    category: expense?.category ?? EXPENSE_CATEGORIES[0],
    expense_date: expense?.expense_date ?? todayIso(),
    currency: expense?.currency ?? workspaceCurrency,
    amount: expense?.amount ?? "",
    tax_amount: expense?.tax_amount ?? "0.00",
    is_deductible: expense?.is_deductible ?? true,
    notes: expense?.notes ?? "",
  };
}

export function ExpenseDrawer({ expense, workspaceCurrency, readOnlyReason, onSaved, onClose }: Props) {
  const isEdit = expense !== null;
  const readOnly = readOnlyReason !== null;
  const [form, setForm] = useState<FormState>(() => toForm(expense, workspaceCurrency));
  const [busy, setBusy] = useState(false);
  const { fieldErrors, message, handle, clear } = useFormErrors();

  useEffect(() => {
    setForm(toForm(expense, workspaceCurrency));
    clear();
  }, [expense, workspaceCurrency, clear]);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") onClose();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const canSubmit =
    !busy &&
    !readOnly &&
    form.vendor.trim().length > 0 &&
    form.category.trim().length > 0 &&
    Number(form.amount) > 0;

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (readOnly) return;
    clear();
    setBusy(true);
    try {
      const payload: ExpenseInput = {
        vendor: form.vendor.trim(),
        category: form.category.trim(),
        expense_date: form.expense_date,
        currency: form.currency,
        amount: form.amount,
        tax_amount: form.tax_amount || "0.00",
        is_deductible: form.is_deductible,
        notes: blankToNull(form.notes),
      };
      if (isEdit && expense) {
        const updated = await api.updateExpense(expense.id, payload);
        onSaved(updated, false);
      } else {
        const created = await api.createExpense(payload);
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
      <aside className="drawer" role="dialog" aria-modal="true" aria-labelledby="expense-drawer-title">
        <header className="drawer__header">
          <div>
            <h2 id="expense-drawer-title">{isEdit ? "Edit expense" : "Log expense"}</h2>
            <p className="muted">Track vendor costs, tax paid, and deductibility.</p>
          </div>
          <button type="button" className="button button--icon" onClick={onClose} aria-label="Close">
            ×
          </button>
        </header>

        <form onSubmit={onSubmit} noValidate className="drawer__body">
          {readOnly && (
            <p className="alert" role="presentation">
              {readOnlyReason}
            </p>
          )}
          {message && (
            <p className="alert" role="alert" data-testid="expense-form-error">
              {message}
            </p>
          )}

          <fieldset disabled={readOnly || busy}>
            <legend>Expense details</legend>
            <label className="field">
              <span>Vendor *</span>
              <input
                name="vendor"
                required
                placeholder="e.g. JetBrains, Hetzner, CFR"
                value={form.vendor}
                onChange={(e) => setForm((f) => ({ ...f, vendor: e.target.value }))}
              />
              {fieldErrors.vendor && <small className="field__error">{fieldErrors.vendor}</small>}
            </label>

            <div className="field-row">
              <label className="field">
                <span>Category *</span>
                <select
                  name="category"
                  value={form.category}
                  onChange={(e) => setForm((f) => ({ ...f, category: e.target.value }))}
                >
                  {EXPENSE_CATEGORIES.map((cat) => (
                    <option key={cat} value={cat}>
                      {cat}
                    </option>
                  ))}
                </select>
                {fieldErrors.category && <small className="field__error">{fieldErrors.category}</small>}
              </label>

              <label className="field">
                <span>Date *</span>
                <input
                  type="date"
                  name="expense_date"
                  value={form.expense_date}
                  onChange={(e) => setForm((f) => ({ ...f, expense_date: e.target.value }))}
                />
                {fieldErrors.expense_date && <small className="field__error">{fieldErrors.expense_date}</small>}
              </label>
            </div>

            <div className="field-row">
              <label className="field">
                <span>Amount (incl. tax) *</span>
                <input
                  type="number"
                  step="0.01"
                  min="0.01"
                  name="amount"
                  value={form.amount}
                  onChange={(e) => setForm((f) => ({ ...f, amount: e.target.value }))}
                />
                {fieldErrors.amount && <small className="field__error">{fieldErrors.amount}</small>}
              </label>
              <label className="field">
                <span>Tax / VAT included</span>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  name="tax_amount"
                  value={form.tax_amount}
                  onChange={(e) => setForm((f) => ({ ...f, tax_amount: e.target.value }))}
                />
                {fieldErrors.tax_amount && <small className="field__error">{fieldErrors.tax_amount}</small>}
              </label>
              <label className="field">
                <span>Currency</span>
                <select
                  name="currency"
                  value={form.currency}
                  onChange={(e) => setForm((f) => ({ ...f, currency: e.target.value }))}
                >
                  {COMMON_CURRENCIES.map((code) => (
                    <option key={code} value={code}>
                      {code}
                    </option>
                  ))}
                </select>
              </label>
            </div>

            <label className="checkbox" style={{ marginBottom: "0.9rem" }}>
              <input
                type="checkbox"
                style={{ width: "auto" }}
                checked={form.is_deductible}
                onChange={(e) => setForm((f) => ({ ...f, is_deductible: e.target.checked }))}
              />
              Tax-deductible business expense
            </label>

            <label className="field">
              <span>Notes</span>
              <textarea
                rows={3}
                value={form.notes}
                onChange={(e) => setForm((f) => ({ ...f, notes: e.target.value }))}
              />
            </label>
          </fieldset>

          <footer className="drawer__footer">
            <button type="button" className="button" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="button button--primary" disabled={!canSubmit} data-testid="expense-save">
              {busy ? "Saving…" : isEdit ? "Save changes" : "Add expense"}
            </button>
          </footer>
        </form>
      </aside>
    </div>
  );
}
