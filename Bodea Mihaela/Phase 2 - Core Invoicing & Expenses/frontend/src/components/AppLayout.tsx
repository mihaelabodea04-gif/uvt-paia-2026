import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../hooks/useAuth";

export function AppLayout() {
  const { session, isOwner, logout } = useAuth();
  const navigate = useNavigate();

  async function handleLogout() {
    await logout();
    navigate("/login", { replace: true });
  }

  return (
    <div className="app">
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <aside className="sidebar">
        <div className="sidebar__brand">
          <span className="sidebar__mark">FL</span>
          <div>
            <strong>Freelance Ledger</strong>
            <span className="sidebar__workspace" data-testid="workspace-name">
              {session?.workspace.business_name}
            </span>
          </div>
        </div>

        <nav className="sidebar__nav" aria-label="Main">
          <NavLink to="/clients" className={({ isActive }) => (isActive ? "nav-link is-active" : "nav-link")}>
            Clients
          </NavLink>
          <NavLink to="/invoices" className={({ isActive }) => (isActive ? "nav-link is-active" : "nav-link")}>
            Invoices
          </NavLink>
          <NavLink to="/expenses" className={({ isActive }) => (isActive ? "nav-link is-active" : "nav-link")}>
            Expenses
          </NavLink>
          <NavLink
            to="/settings"
            className={({ isActive }) => (isActive ? "nav-link is-active" : "nav-link")}
          >
            Business profile
          </NavLink>
          <span className="nav-link is-disabled" title="Phase 4">
            Reports <em>Phase 4</em>
          </span>
        </nav>

        <div className="sidebar__footer">
          <div className="sidebar__user">
            <span>{session?.user.full_name}</span>
            <span className={isOwner ? "badge badge--owner" : "badge"} data-testid="role-badge">
              {isOwner ? "Owner" : "Accountant · read-only"}
            </span>
          </div>
          <button type="button" className="button button--ghost" onClick={handleLogout}>
            Sign out
          </button>
        </div>
      </aside>

      <main id="main" className="content">
        <Outlet />
      </main>
    </div>
  );
}
