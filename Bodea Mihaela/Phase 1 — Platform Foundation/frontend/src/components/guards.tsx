import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../hooks/useAuth";

/** Sends unauthenticated users to /login and remembers where they were going. */
export function RequireAuth() {
  const { status } = useAuth();
  const location = useLocation();

  if (status === "loading") return <SplashLoader />;
  if (status === "anonymous") {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }
  return <Outlet />;
}

/** Keeps signed-in users away from /login and /register. */
export function RedirectIfAuthenticated() {
  const { status } = useAuth();
  if (status === "loading") return <SplashLoader />;
  if (status === "authenticated") return <Navigate to="/" replace />;
  return <Outlet />;
}

export function SplashLoader() {
  return (
    <div className="splash" role="status" aria-live="polite">
      <div className="splash__mark">FL</div>
      <p>Loading your workspace…</p>
    </div>
  );
}
