// TanStack Query hooks for signing in and out. Components use these, never axios directly.
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useAuthStore } from "@/stores/auth";
import type { InvitationAccept, LoginRequest, Me, SignupRequest, TokenResponse } from "@/types";
import { api, refreshAccessToken } from "./client";

/** Save tokens, then load who we are. */
async function startSession(tokens: TokenResponse) {
  useAuthStore.getState().setAccessToken(tokens.access_token); // refresh token arrives as a cookie
  const { data } = await api.get<Me>("/auth/me");
  useAuthStore.getState().setUser(data);
  return data;
}

/** On page load: try to renew the session using the refresh cookie (if there is one). */
export async function restoreSession() {
  const token = await refreshAccessToken();
  if (!token) {
    useAuthStore.getState().clear();
    return;
  }
  try {
    const { data } = await api.get<Me>("/auth/me");
    useAuthStore.getState().setUser(data);
  } catch {
    useAuthStore.getState().clear();
  }
}

export function useLogin() {
  return useMutation({
    mutationFn: async (body: LoginRequest) => startSession((await api.post<TokenResponse>("/auth/login", body)).data),
  });
}

export function useSignup() {
  return useMutation({
    mutationFn: async (body: SignupRequest) => startSession((await api.post<TokenResponse>("/auth/signup", body)).data),
  });
}

export function useAcceptInvite() {
  return useMutation({
    mutationFn: async (body: InvitationAccept) =>
      startSession((await api.post<TokenResponse>("/invitations/accept", body)).data),
  });
}

export function useForgotPassword() {
  return useMutation({ mutationFn: (email: string) => api.post("/auth/forgot-password", { email }) });
}

export function useResetPassword() {
  return useMutation({
    mutationFn: (body: { token: string; new_password: string }) => api.post("/auth/reset-password", body),
  });
}

export function useLogout() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      try {
        await api.post("/auth/logout", {}); // the backend clears the cookies
      } catch {
        // Sign out locally even if the server call fails.
      }
    },
    onSettled: () => {
      useAuthStore.getState().clear();
      queryClient.clear(); // forget cached data from this account
    },
  });
}
