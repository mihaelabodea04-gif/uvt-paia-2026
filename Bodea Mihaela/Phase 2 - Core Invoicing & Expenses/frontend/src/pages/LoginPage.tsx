import { useState } from "react";
import type { FormEvent } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../hooks/useAuth";
import { useFormErrors } from "../hooks/useFormErrors";

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const { message, handle, clear } = useFormErrors();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);

  const redirectTo = (location.state as { from?: string } | null)?.from ?? "/clients";

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    clear();
    setBusy(true);
    try {
      await login(email, password);
      navigate(redirectTo, { replace: true });
    } catch (error) {
      handle(error);
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthCard
      title="Welcome back"
      subtitle="Sign in to manage your clients and billing."
      footer={
        <>
          New here? <Link to="/register">Create your workspace</Link>
        </>
      }
    >
      <form onSubmit={onSubmit} noValidate>
        {message && (
          <p className="alert" role="alert" data-testid="login-error">
            {message}
          </p>
        )}
        <label className="field">
          <span>Email</span>
          <input
            type="email"
            name="email"
            autoComplete="email"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />
        </label>
        <label className="field">
          <span>Password</span>
          <input
            type="password"
            name="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
        </label>
        <button type="submit" className="button button--primary button--block" disabled={busy}>
          {busy ? "Signing in…" : "Sign in"}
        </button>
      </form>
    </AuthCard>
  );
}

export function AuthCard({
  title,
  subtitle,
  children,
  footer,
}: {
  title: string;
  subtitle: string;
  children: React.ReactNode;
  footer: React.ReactNode;
}) {
  return (
    <div className="auth">
      <div className="auth__panel">
        <div className="auth__brand">
          <span className="sidebar__mark">FL</span>
          <span>Freelance Ledger</span>
        </div>
        <h1>{title}</h1>
        <p className="auth__subtitle">{subtitle}</p>
        {children}
        <p className="auth__footer">{footer}</p>
      </div>
      <div className="auth__aside" aria-hidden="true">
        <h2>Billing built for independent work.</h2>
        <ul>
          <li>Clients, invoices and expenses in one place</li>
          <li>Multiple currencies with one reporting currency</li>
          <li>Read-only access for your accountant</li>
        </ul>
      </div>
    </div>
  );
}
