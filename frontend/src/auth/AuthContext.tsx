/*
 * Keeps track of who is signed in, and shares it with every page.
 *
 * Use it in a component with:  const { me, login, logout } = useAuth();
 * Tokens live in localStorage (see api/client.ts), so a page reload keeps you signed in.
 */
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api, setSessionExpiredHandler, tokenStore } from "../api/client";
import type { Me, Tokens } from "../api/types";

export interface SignupInput {
  organization_name: string;
  tracking_prefix: string;
  full_name: string;
  email: string;
  password: string;
}

interface AuthValue {
  me: Me | null; // the signed-in user (null = signed out)
  loading: boolean; // true while we check a saved session on first load
  login: (email: string, password: string) => Promise<void>;
  signup: (input: SignupInput) => Promise<void>;
  /** Save tokens from somewhere else (e.g. accepting an invitation) and load the user. */
  startSession: (tokens: Tokens) => Promise<void>;
  logout: () => Promise<void>;
  /** Re-load the user from the backend (after editing your profile, for example). */
  reloadMe: () => Promise<void>;
  setMe: (me: Me) => void;
}

const AuthContext = createContext<AuthValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const [loading, setLoading] = useState(true);

  const reloadMe = useCallback(async () => {
    setMe(await api<Me>("/auth/me"));
  }, []);

  // On first load: if we have a saved token, find out who it belongs to.
  useEffect(() => {
    setSessionExpiredHandler(() => setMe(null)); // ProtectedRoute then redirects to /login
    if (!tokenStore.access) {
      setLoading(false);
      return;
    }
    reloadMe()
      .catch(() => tokenStore.clear())
      .finally(() => setLoading(false));
  }, [reloadMe]);

  const startSession = useCallback(
    async (tokens: Tokens) => {
      tokenStore.save(tokens);
      await reloadMe();
    },
    [reloadMe],
  );

  const login = useCallback(
    async (email: string, password: string) => {
      await startSession(await api<Tokens>("/auth/login", { method: "POST", body: { email, password }, auth: false }));
    },
    [startSession],
  );

  const signup = useCallback(
    async (input: SignupInput) => {
      await startSession(await api<Tokens>("/auth/signup", { method: "POST", body: input, auth: false }));
    },
    [startSession],
  );

  const logout = useCallback(async () => {
    try {
      await api("/auth/logout", { method: "POST", body: { refresh_token: tokenStore.refresh } });
    } catch {
      // Even if the server call fails, we still sign out locally.
    }
    tokenStore.clear();
    setMe(null);
  }, []);

  const value = useMemo(
    () => ({ me, loading, login, signup, startSession, logout, reloadMe, setMe }),
    [me, loading, login, signup, startSession, logout, reloadMe],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
