import { useState } from "react";
import type { FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../hooks/useAuth";
import { COMMON_CURRENCIES, useFormErrors } from "../hooks/useFormErrors";
import { AuthCard } from "./LoginPage";

export function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const { fieldErrors, message, handle, clear } = useFormErrors();
  const [form, setForm] = useState({
    full_name: "",
    email: "",
    business_name: "",
    base_currency: "EUR",
    password: "",
  });
  const [busy, setBusy] = useState(false);

  function update(field: keyof typeof form, value: string) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    clear();
    setBusy(true);
    try {
      await register(form);
      navigate("/clients", { replace: true });
    } catch (error) {
      handle(error);
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthCard
      title="Create your workspace"
      subtitle="Your business profile and reporting currency, set up in one step."
      footer={
        <>
          Already have an account? <Link to="/login">Sign in</Link>
        </>
      }
    >
      <form onSubmit={onSubmit} noValidate>
        {message && (
          <p className="alert" role="alert" data-testid="register-error">
            {message}
          </p>
        )}
        <label className="field">
          <span>Your name</span>
          <input
            name="full_name"
            autoComplete="name"
            required
            value={form.full_name}
            onChange={(event) => update("full_name", event.target.value)}
          />
          {fieldErrors.full_name && <small className="field__error">{fieldErrors.full_name}</small>}
        </label>
        <label className="field">
          <span>Email</span>
          <input
            type="email"
            name="email"
            autoComplete="email"
            required
            value={form.email}
            onChange={(event) => update("email", event.target.value)}
          />
          {fieldErrors.email && <small className="field__error">{fieldErrors.email}</small>}
        </label>
        <label className="field">
          <span>Business name</span>
          <input
            name="business_name"
            required
            value={form.business_name}
            onChange={(event) => update("business_name", event.target.value)}
          />
          {fieldErrors.business_name && <small className="field__error">{fieldErrors.business_name}</small>}
        </label>
        <label className="field">
          <span>Reporting currency</span>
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
          <small className="field__hint">Invoices and reports are converted to this currency.</small>
        </label>
        <label className="field">
          <span>Password</span>
          <input
            type="password"
            name="password"
            autoComplete="new-password"
            minLength={10}
            required
            value={form.password}
            onChange={(event) => update("password", event.target.value)}
          />
          <small className={fieldErrors.password ? "field__error" : "field__hint"}>
            {fieldErrors.password ?? "At least 10 characters."}
          </small>
        </label>
        <button type="submit" className="button button--primary button--block" disabled={busy}>
          {busy ? "Creating workspace…" : "Create workspace"}
        </button>
      </form>
    </AuthCard>
  );
}
