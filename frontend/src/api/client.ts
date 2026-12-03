/*
 * The Axios client every API call goes through.
 *
 *  1. Adds "Authorization: Bearer <access token>" (the token is kept in memory only).
 *  2. If the backend answers 401 (access token expired after 15 min), it refreshes the token ONCE
 *     and repeats the request. Several requests failing together share ONE refresh call,
 *     because the backend rotates refresh tokens (an old one stops working).
 *  3. If the refresh fails, the user is signed out; the route guards then show /login.
 *  4. Errors are turned into ApiError (status, code, message, details).
 *
 * How the refresh works: the refresh token is an httpOnly cookie (`pt_refresh`) that the browser
 * sends by itself because of `withCredentials: true`. To prove the request really comes from our
 * site (CSRF protection), we copy the readable `pt_csrf` cookie into the `X-CSRF-Token` header.
 * The backend also returns that value in an `X-CSRF-Token` response header, which we remember.
 */
import axios, { AxiosError, type InternalAxiosRequestConfig } from "axios";
import { env } from "@/lib/env";
import { useAuthStore } from "@/stores/auth";
import { useUiStore } from "@/stores/ui";
import type { TokenResponse } from "@/types";
import { toApiError } from "./errors";

const CSRF_COOKIE = "pt_csrf";
const CSRF_HEADER = "X-CSRF-Token";
let csrfFromHeader: string | null = null; // last value the backend sent in the response header

function readCsrf(): string | null {
  for (const part of document.cookie.split(";")) {
    const [name, ...rest] = part.trim().split("=");
    if (name === CSRF_COOKIE) return decodeURIComponent(rest.join("="));
  }
  return csrfFromHeader;
}

/** Remember the CSRF value if the backend sent one in a response header. */
function rememberCsrf(headers: unknown) {
  const value = (headers as Record<string, string> | undefined)?.["x-csrf-token"];
  if (value) csrfFromHeader = value;
}

// paramsSerializer: send lists as status=a&status=b (what the backend expects), not status[]=a.
export const api = axios.create({ baseURL: env.apiUrl, withCredentials: true, paramsSerializer: { indexes: null } });

// A plain client WITHOUT the interceptors below, used for the refresh call itself.
export const refreshClient = axios.create({ baseURL: env.apiUrl, withCredentials: true });

// Endpoints where a 401 means "wrong password" etc., not "token expired".
const NO_REFRESH = ["/auth/login", "/auth/signup", "/auth/refresh", "/auth/forgot-password", "/auth/reset-password", "/invitations/accept"];

// ---------------------------------------------------------------- refresh (shared)
let refreshing: Promise<string | null> | null = null;

/** Get a new access token. Returns null if the session can't be renewed. */
export function refreshAccessToken(): Promise<string | null> {
  refreshing ??= (async () => {
    const csrf = readCsrf();
    try {
      const res = await refreshClient.post<TokenResponse>("/auth/refresh", {}, {
        headers: csrf ? { [CSRF_HEADER]: csrf } : undefined,
      });
      rememberCsrf(res.headers);
      // The backend has already replaced the refresh cookie; we keep the new access token.
      useAuthStore.getState().setAccessToken(res.data.access_token);
      return res.data.access_token;
    } catch {
      return null;
    } finally {
      refreshing = null;
    }
  })();
  return refreshing;
}

// ---------------------------------------------------------------- request: add the token
api.interceptors.request.use((config) => {
  const token = useAuthStore.getState().accessToken;
  if (token) config.headers.Authorization = `Bearer ${token}`;
  const csrf = readCsrf();
  if (csrf && config.method && config.method !== "get") config.headers[CSRF_HEADER] = csrf;
  return config;
});

// ---------------------------------------------------------------- response: refresh once on 401
type RetryConfig = InternalAxiosRequestConfig & { _retried?: boolean };

api.interceptors.response.use(
  (response) => {
    rememberCsrf(response.headers);
    return response;
  },
  async (error: AxiosError) => {
    const config = error.config as RetryConfig | undefined;
    const url = config?.url ?? "";
    if (error.response?.status === 401 && config && !config._retried && !NO_REFRESH.some((p) => url.startsWith(p))) {
      config._retried = true;
      const token = await refreshAccessToken();
      if (token) {
        config.headers.Authorization = `Bearer ${token}`;
        return api(config);
      }
      useAuthStore.getState().clear(); // refresh failed: signed out -> guards redirect to /login
    }
    const apiError = toApiError(error);
    // 402 = the plan's limit is reached: open the "Upgrade your plan" dialog anywhere in the app.
    if (apiError.status === 402 && apiError.code?.toUpperCase() === "PLAN_LIMIT_REACHED") {
      useUiStore.getState().showUpgrade(apiError);
    }
    return Promise.reject(apiError);
  },
);
