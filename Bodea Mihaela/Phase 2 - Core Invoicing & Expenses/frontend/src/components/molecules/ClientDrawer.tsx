import { useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";
import { api } from "../../services/api";
import type { Client, ClientInput } from "../../services/types";
import { blankToNull, COMMON_CURRENCIES, EU_COUNTRIES, useFormErrors } from "../../hooks/useFormErrors";

interface Props {
  client: Client | null;
  workspaceCurrency: string;
  readOnlyReason: string | null;
  onSaved: (client: Client, created: boolean) => void;
  onClose: () => void;
}

interface FormState {
  name: string;
  email: string;
  contact_name: string;
  phone: string;
  tax_id: string;
  address_line1: string;
  address_line2: string;
  city: string;
  postal_code: string;
  country_code: string;
  default_currency: string;
  payment_terms_days: string;
  notes: string;
}

function toForm(client: Client | null): FormState {
  return {
    name: client?.name ?? "",
    email: client?.email ?? "",
    contact_name: client?.contact_name ?? "",
    phone: client?.phone ?? "",
    tax_id: client?.tax_id ?? "",
    address_line1: client?.address_line1 ?? "",
    address_line2: client?.address_line2 ?? "",
    city: client?.city ?? "",
    postal_code: client?.postal_code ?? "",
    country_code: client?.country_code ?? "",
    default_currency: client?.default_currency ?? "",
    payment_terms_days: String(client?.payment_terms_days ?? 15),
    notes: client?.notes ?? "",
  };
}

export function ClientDrawer({ client, workspaceCurrency, readOnlyReason, onSaved, onClose }: Props) {
  const [form, setForm] = useState<FormState>(() => toForm(client));
  const [busy, setBusy] = useState(false);
  const { fieldErrors, message, handle, clear } = useFormErrors();
  const readOnly = readOnlyReason !== null;
  const isEdit = client !== null;

  useEffect(() => {
    setForm(toForm(client));
    clear();
  }, [client, clear]);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") onClose();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  function update(field: keyof FormState, value: string) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  /** Only send what changed — the API is a merge patch, and unchanged fields must stay untouched. */
  const patch = useMemo(() => {
    if (!client) return null;
    const next = buildInput(form);
    const diff: Partial<ClientInput> = {};
    for (const key of Object.keys(next) as Array<keyof ClientInput>) {
      const current = client[key as keyof Client] ?? null;
      if (next[key] !== current) {
        (diff as Record<string, unknown>)[key] = next[key];
      }
    }
    return diff;
  }, [client, form]);

  const hasChanges = isEdit
    ? patch !== null && Object.keys(patch).length > 0
    : form.name.trim().length > 0;
  // Nothing to submit: an edit with no modifications, or a new client without a name.
  const canSubmit = !busy && hasChanges && form.name.trim().length > 0;

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (readOnly) return;
    clear();
    setBusy(true);
    try {
      if (isEdit) {
        const updated = await api.updateClient(client.id, patch ?? {});
        onSaved(updated, false);
      } else {
        const created = await api.createClient(buildInput(form));
        onSaved(created, true);
      }
    } catch (error) {
      handle(error);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="drawer-backdrop" onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
      <aside
        className="drawer"
        role="dialog"
        aria-modal="true"
        aria-labelledby="client-drawer-title"
        data-testid="client-drawer"
      >
        <header className="drawer__header">
          <div>
            <h2 id="client-drawer-title">{isEdit ? "Edit client" : "New client"}</h2>
            <p className="muted">
              {isEdit ? "Changes are saved with a merge patch — untouched fields stay as they are." : "Only the name is required."}
            </p>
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
            <p className="alert" role="alert" data-testid="client-form-error">
              {message}
            </p>
          )}

          <fieldset disabled={readOnly || busy}>
            <legend>Identity</legend>
            <label className="field">
              <span>Name *</span>
              <input name="name" required value={form.name} onChange={(event) => update("name", event.target.value)} />
              {fieldErrors.name && <small className="field__error">{fieldErrors.name}</small>}
            </label>
            <label className="field">
              <span>Contact person</span>
              <input value={form.contact_name} onChange={(event) => update("contact_name", event.target.value)} />
            </label>
            <div className="field-row">
              <label className="field">
                <span>Email</span>
                <input
                  type="email"
                  name="email"
                  value={form.email}
                  onChange={(event) => update("email", event.target.value)}
                />
                {fieldErrors.email && <small className="field__error">{fieldErrors.email}</small>}
              </label>
              <label className="field">
                <span>Phone</span>
                <input value={form.phone} onChange={(event) => update("phone", event.target.value)} />
              </label>
            </div>
            <label className="field">
              <span>Tax / VAT ID</span>
              <input
                name="tax_id"
                value={form.tax_id}
                onChange={(event) => update("tax_id", event.target.value)}
                placeholder="RO123456789"
              />
              {fieldErrors.tax_id && <small className="field__error">{fieldErrors.tax_id}</small>}
            </label>
          </fieldset>

          <fieldset disabled={readOnly || busy}>
            <legend>Billing address</legend>
            <label className="field">
              <span>Address line 1</span>
              <input value={form.address_line1} onChange={(event) => update("address_line1", event.target.value)} />
            </label>
            <label className="field">
              <span>Address line 2</span>
              <input value={form.address_line2} onChange={(event) => update("address_line2", event.target.value)} />
            </label>
            <div className="field-row">
              <label className="field">
                <span>City</span>
                <input value={form.city} onChange={(event) => update("city", event.target.value)} />
              </label>
              <label className="field">
                <span>Postal code</span>
                <input value={form.postal_code} onChange={(event) => update("postal_code", event.target.value)} />
              </label>
            </div>
            <label className="field">
              <span>Country</span>
              <select
                name="country_code"
                value={form.country_code}
                onChange={(event) => update("country_code", event.target.value)}
              >
                <option value="">—</option>
                {EU_COUNTRIES.map((country) => (
                  <option key={country.code} value={country.code}>
                    {country.name} ({country.code})
                  </option>
                ))}
              </select>
              {fieldErrors.country_code && <small className="field__error">{fieldErrors.country_code}</small>}
            </label>
          </fieldset>

          <fieldset disabled={readOnly || busy}>
            <legend>Billing terms</legend>
            <div className="field-row">
              <label className="field">
                <span>Currency</span>
                <select
                  name="default_currency"
                  value={form.default_currency}
                  onChange={(event) => update("default_currency", event.target.value)}
                >
                  <option value="">Workspace ({workspaceCurrency})</option>
                  {COMMON_CURRENCIES.map((code) => (
                    <option key={code} value={code}>
                      {code}
                    </option>
                  ))}
                </select>
                {fieldErrors.default_currency && (
                  <small className="field__error">{fieldErrors.default_currency}</small>
                )}
              </label>
              <label className="field">
                <span>Payment terms (days)</span>
                <input
                  type="number"
                  min={0}
                  max={365}
                  name="payment_terms_days"
                  value={form.payment_terms_days}
                  onChange={(event) => update("payment_terms_days", event.target.value)}
                />
                {fieldErrors.payment_terms_days && (
                  <small className="field__error">{fieldErrors.payment_terms_days}</small>
                )}
              </label>
            </div>
            <label className="field">
              <span>Notes</span>
              <textarea rows={3} value={form.notes} onChange={(event) => update("notes", event.target.value)} />
            </label>
          </fieldset>

          <footer className="drawer__footer">
            <button type="button" className="button" onClick={onClose}>
              Cancel
            </button>
            <button
              type="submit"
              className="button button--primary"
              disabled={readOnly || !canSubmit}
              data-testid="client-save"
            >
              {busy ? "Saving…" : isEdit ? "Save changes" : "Create client"}
            </button>
          </footer>
        </form>
      </aside>
    </div>
  );
}

function buildInput(form: FormState): ClientInput {
  return {
    name: form.name.trim(),
    email: blankToNull(form.email),
    contact_name: blankToNull(form.contact_name),
    phone: blankToNull(form.phone),
    tax_id: blankToNull(form.tax_id),
    address_line1: blankToNull(form.address_line1),
    address_line2: blankToNull(form.address_line2),
    city: blankToNull(form.city),
    postal_code: blankToNull(form.postal_code),
    country_code: blankToNull(form.country_code),
    default_currency: blankToNull(form.default_currency),
    payment_terms_days: Number(form.payment_terms_days || 0),
    notes: blankToNull(form.notes),
  };
}
