import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import type { ReactNode } from "react";
import { api } from "../services/api";
import type { AuthWorkspace, Role, User } from "../services/types";

interface Session {
  user: User;
  workspace: AuthWorkspace;
  role: Role;
}

interface AuthContextValue {
  status: "loading" | "authenticated" | "anonymous";
  session: Session | null;
  isOwner: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (input: {
    email: string;
    password: string;
    full_name: string;
    business_name: string;
    base_currency: string;
  }) => Promise<void>;
  logout: () => Promise<void>;
  /** Re-fetch the session (e.g. after the workspace profile changes). */
  reload: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<AuthContextValue["status"]>("loading");
  const [session, setSession] = useState<Session | null>(null);
  const bootstrapped = useRef(false);

  const apply = useCallback((next: Session | null) => {
    setSession(next);
    setStatus(next ? "authenticated" : "anonymous");
  }, []);

  const reload = useCallback(async () => {
    try {
      const me = await api.me();
      apply({ user: me.user, workspace: me.workspace, role: me.role });
    } catch {
      apply(null);
    }
  }, [apply]);

  useEffect(() => {
    if (bootstrapped.current) return;
    bootstrapped.current = true;

    // The access token is memory-only, so a reload starts anonymous. If the session marker cookie is
    // present we silently obtain a new access token and restore the session; if it is absent there is
    // no session to restore, so we skip the request entirely (no pointless 401 in the console).
    (async () => {
      if (!api.mayHaveSession()) {
        apply(null);
        return;
      }
      const refreshed = await api.refresh();
      if (!refreshed) {
        apply(null);
        return;
      }
      await reload();
    })();
  }, [apply, reload]);

  useEffect(
    () =>
      api.onUnauthorized(() => {
        apply(null);
      }),
    [apply],
  );

  const login = useCallback(
    async (email: string, password: string) => {
      const result = await api.login(email, password);
      apply({ user: result.user, workspace: result.workspace, role: result.role });
    },
    [apply],
  );

  const register = useCallback<AuthContextValue["register"]>(
    async (input) => {
      const result = await api.register(input);
      apply({ user: result.user, workspace: result.workspace, role: result.role });
    },
    [apply],
  );

  const logout = useCallback(async () => {
    await api.logout();
    apply(null);
  }, [apply]);

  const value = useMemo<AuthContextValue>(
    () => ({ status, session, isOwner: session?.role === "owner", login, register, logout, reload }),
    [status, session, login, register, logout, reload],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside <AuthProvider>");
  return context;
}
