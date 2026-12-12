import { ReactNode, createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { ApiError, api, setCsrfToken, setUnauthorizedHandler } from "../lib/api";
import type { AuthPayload, Me, Permission } from "../types";

type Status = "loading" | "anon" | "authed" | "error";

interface AuthCtx {
  status: Status;
  user: Me | null;
  can: (permission: Permission) => boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  applyAuth: (payload: AuthPayload) => void;
  retry: () => void;
}

const Ctx = createContext<AuthCtx | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<{ status: Status; user: Me | null }>({ status: "loading", user: null });

  const applyAuth = useCallback((p: AuthPayload) => {
    setCsrfToken(p.csrf_token);
    setState({ status: "authed", user: p.user });
  }, []);

  const toAnon = useCallback(() => {
    setCsrfToken(null);
    setState({ status: "anon", user: null });
  }, []);

  const bootstrap = useCallback(() => {
    setState({ status: "loading", user: null });
    api<AuthPayload>("/auth/me")
      .then(applyAuth)
      .catch((err) => (err instanceof ApiError && err.status === 0 ? setState({ status: "error", user: null }) : toAnon()));
  }, [applyAuth, toAnon]);

  useEffect(() => {
    setUnauthorizedHandler(toAnon); // any 401 (expired/revoked session) returns the user to the sign-in screen
    bootstrap();
    return () => setUnauthorizedHandler(null);
  }, [bootstrap, toAnon]);

  const login = useCallback(
    async (email: string, password: string) => {
      applyAuth(await api<AuthPayload>("/auth/login", { method: "POST", body: { email, password } }));
    },
    [applyAuth],
  );

  const logout = useCallback(async () => {
    try {
      await api("/auth/logout", { method: "POST" });
    } finally {
      toAnon();
    }
  }, [toAnon]);

  const value = useMemo<AuthCtx>(
    () => ({
      ...state,
      can: (permission) => state.user?.permissions.includes(permission) ?? false,
      login,
      logout,
      applyAuth,
      retry: bootstrap,
    }),
    [state, login, logout, applyAuth, bootstrap],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAuth(): AuthCtx {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
