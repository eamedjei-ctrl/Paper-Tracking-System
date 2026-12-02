/*
 * Who is signed in (Zustand store).
 *
 * - The ACCESS token lives only in memory (this store) — never in localStorage.
 * - The REFRESH token is an httpOnly cookie (`pt_refresh`) set by the backend. JavaScript can't
 *   read it at all, which protects it from malicious scripts. The browser sends it automatically
 *   to /auth/refresh (see src/api/client.ts).
 */
import { create } from "zustand";
import type { Me } from "@/types";

type Status = "loading" | "signedIn" | "signedOut";

interface AuthState {
  accessToken: string | null;
  user: Me | null;
  status: Status;
  setAccessToken: (access: string) => void;
  setUser: (user: Me) => void;
  /** Forget everything locally (the API call to /auth/logout is done elsewhere). */
  clear: () => void;
}

export const useAuthStore = create<AuthState>((set) => ({
  accessToken: null,
  user: null,
  status: "loading",
  setAccessToken: (accessToken) => set({ accessToken }),
  setUser: (user) => set({ user, status: "signedIn" }),
  clear: () => set({ accessToken: null, user: null, status: "signedOut" }),
}));
