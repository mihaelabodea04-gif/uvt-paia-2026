import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { useAuth } from "../hooks/useAuth";
import { blankToNull, COMMON_CURRENCIES, EU_COUNTRIES, useFormErrors } from "../hooks/useFormErrors";
import { ApiError, api } from "../services/api";
import type { Workspace, WorkspacePatch } from "../services/types";

interface FormState {
  business_name: string;
  legal_name: string;
  tax_id: string;
  address_line1: string;
  address_line2: string;
  city: string;
  postal_code: string;
  country_code: string;
  base_currency: string;
  fiscal_year_start_month: string;
  fiscal_year_start_day: string;
  iban: string;
  bank_name: string;
  logo_url: string;
}

function toForm(workspace: Workspace | null): FormState {
  return {
    business_name: workspace?.business_name ?? "",
    legal_name: workspace?.legal_name ?? "",
    tax_id: workspace?.tax_id ?? "",
    address_line1: workspace?.address_line1 ?? "",
    address_line2: workspace?.address_line2 ?? "",
    city: workspace?.city ?? "",
    postal_code: workspace?.postal_code ?? "",
    country_code: workspace?.country_code ?? "",
    base_currency: workspace?.base_currency ?? "EUR",
    fiscal_year_start_month: String(workspace?.fiscal_year_start_month ?? 1),
    fiscal_year_start_day: String(workspace?.fiscal_year_start_day ?? 1),
    iban: workspace?.iban ?? "",
    bank_name: workspace?.bank_name ?? "",
    logo_url: workspace?.logo_url ?? "",
  };
}

const MONTHS = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December",
];

export function WorkspaceSettingsPage() {
  const { isOwner, reload } = useAuth();
  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [form, setForm] = useState<FormState>(() => toForm(null));
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);
  const { fieldErrors, message, handle, clear } = useFormErrors();

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const profile = await api.getWorkspace();
        if (cancelled) return;
        setWorkspace(profile);
        setForm(toForm(profile));
      } catch (error) {
        if (!cancelled) handle(error);
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [handle]);

  function update(field: keyof FormState, value: string) {
    setSaved(false);
    setForm((current) => ({ ...current, [field]: value }));
  }

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (!workspace || !isOwner) return;
    clear();
    setBusy(true);
    try {
      const patch = buildPatch(form, workspace);
      const updated = Object.keys(patch).length > 0 ? await api.updateWorkspace(patch) : workspace;
      setWorkspace(updated);
      setForm(toForm(updated));
      setSaved(true);
      // The sidebar shows the business name and currency, so refresh the cached session too.
      await reload();
    } catch (error) {
      if (error instanceof ApiError) handle(error);
      else handle(error);
    } finally {
      setBusy(false);
    }
  }

  if (loading) return <p className="muted">Loading profile…</p>;

  return (
    <section>
      <header className="page-header">
        <div>
          <h1>Business profile</h1>
          <p className="muted">
            This information appears on every invoice. Base currency is used for reporting conversions.
          </p>
        </div>
      </header>

      {!isOwner && (
        <p className="alert" role="presentation">
          You have read-only access — only the workspace owner can change these details.
        </p>
      )}
      {message && (
        <p className="alert" role="alert" data-testid="settings-error">
          {message}
        </p>
      )}
      {saved && (
        <p className="alert alert--success" role="status" data-testid="settings-saved">
          Profile saved.
        </p>
      )}

      <form onSubmit={onSubmit} noValidate className="card">
        <fieldset disabled={!isOwner || busy}>
          <legend>Identity</legend>
          <label className="field">
            <span>Business name *</span>
            <input
              name="business_name"
              required
              value={form.business_name}
              onChange={(event) => update("business_name", event.target.value)}
            />
            {fieldErrors.business_name && <small className="field__error">{fieldErrors.business_name}</small>}
          </label>
          <div className="field-row">
            <label className="field">
              <span>Legal name</span>
              <input value={form.legal_name} onChange={(event) => update("legal_name", event.target.value)} />
            </label>
            <label className="field">
              <span>Tax / VAT ID</span>
              <input name="tax_id" value={form.tax_id} onChange={(event) => update("tax_id", event.target.value)} />
              {fieldErrors.tax_id && <small className="field__error">{fieldErrors.tax_id}</small>}
            </label>
          </div>
        </fieldset>

        <fieldset disabled={!isOwner || busy}>
          <legend>Address</legend>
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
              <input name="city" value={form.city} onChange={(event) => update("city", event.target.value)} />
            </label>
            <label className="field">
              <span>Postal code</span>
              <input value={form.postal_code} onChange={(event) => update("postal_code", event.target.value)} />
            </label>
            <label className="field">
              <span>Country</span>
              <select value={form.country_code} onChange={(event) => update("country_code", event.target.value)}>
                <option value="">—</option>
                {EU_COUNTRIES.map((country) => (
                  <option key={country.code} value={country.code}>
                    {country.name} ({country.code})
                  </option>
                ))}
              </select>
              {fieldErrors.country_code && <small className="field__error">{fieldErrors.country_code}</small>}
            </label>
          </div>
        </fieldset>

        <fieldset disabled={!isOwner || busy}>
          <legend>Accounting</legend>
          <div className="field-row">
            <label className="field">
              <span>Reporting currency *</span>
              <select
                name="base_currency"
                value={form.base_currency}
                onChange={(event) => update("base_currency", event.target.value)}
              >
                {COMMON_CURRENCIES.map((code) => (
                  <option key={code} value={code}>
                    {code}
                  </option>
                ))}
              </select>
              <small className="field__hint">Locked once invoices exist (Phase 2).</small>
            </label>
            <label className="field">
              <span>Fiscal year starts</span>
              <div className="inline-selects">
                <select
                  aria-label="Fiscal year start day"
                  value={form.fiscal_year_start_day}
                  onChange={(event) => update("fiscal_year_start_day", event.target.value)}
                >
                  {Array.from({ length: 28 }, (_, index) => index + 1).map((day) => (
                    <option key={day} value={day}>
                      {day}
                    </option>
                  ))}
                </select>
                <select
                  aria-label="Fiscal year start month"
                  value={form.fiscal_year_start_month}
                  onChange={(event) => update("fiscal_year_start_month", event.target.value)}
                >
                  {MONTHS.map((month, index) => (
                    <option key={month} value={index + 1}>
                      {month}
                    </option>
                  ))}
                </select>
              </div>
              <small className="field__hint">Days 1–28 only, so every fiscal year has a valid start date.</small>
            </label>
          </div>
        </fieldset>

        <fieldset disabled={!isOwner || busy}>
          <legend>Bank details</legend>
          <div className="field-row">
            <label className="field">
              <span>Bank name</span>
              <input value={form.bank_name} onChange={(event) => update("bank_name", event.target.value)} />
            </label>
            <label className="field">
              <span>IBAN</span>
              <input
                name="iban"
                value={form.iban}
                placeholder="RO49AAAA1B31007593840000"
                onChange={(event) => update("iban", event.target.value)}
              />
              {fieldErrors.iban && <small className="field__error">{fieldErrors.iban}</small>}
            </label>
          </div>
        </fieldset>

        {isOwner && (
          <div className="card__actions">
            <button
              type="button"
              className="button"
              onClick={() => {
                setForm(toForm(workspace));
                clear();
                setSaved(false);
              }}
            >
              Reset
            </button>
            <button type="submit" className="button button--primary" disabled={busy} data-testid="settings-save">
              {busy ? "Saving…" : "Save profile"}
            </button>
          </div>
        )}
      </form>
    </section>
  );
}

/** Merge patch: only fields whose value actually changed are sent. */
function buildPatch(form: FormState, current: Workspace): WorkspacePatch {
  const patch: WorkspacePatch = {};
  const nullable: Array<[keyof FormState, keyof WorkspacePatch]> = [
    ["legal_name", "legal_name"],
    ["tax_id", "tax_id"],
    ["address_line1", "address_line1"],
    ["address_line2", "address_line2"],
    ["city", "city"],
    ["postal_code", "postal_code"],
    ["country_code", "country_code"],
    ["iban", "iban"],
    ["bank_name", "bank_name"],
    ["logo_url", "logo_url"],
  ];
  for (const [field, target] of nullable) {
    const next = blankToNull(form[field]);
    if (next !== (current[target as keyof Workspace] ?? null)) {
      (patch as Record<string, unknown>)[target] = next;
    }
  }
  const businessName = form.business_name.trim();
  if (businessName !== current.business_name) patch.business_name = businessName;
  if (form.base_currency !== current.base_currency) patch.base_currency = form.base_currency;
  const month = Number(form.fiscal_year_start_month);
  const day = Number(form.fiscal_year_start_day);
  if (month !== current.fiscal_year_start_month) patch.fiscal_year_start_month = month;
  if (day !== current.fiscal_year_start_day) patch.fiscal_year_start_day = day;
  return patch;
}

export { buildPatch as _buildPatch };
