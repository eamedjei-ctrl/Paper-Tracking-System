/*
 * The one place that talks to the backend.
 *
 * - Adds "Authorization: Bearer <access token>" to every request.
 * - If the backend says 401 (token expired), it asks for a new token ONCE
 *   using the refresh token, then repeats the original request.
 * - Errors come back as ApiError, with the HTTP status, an error code and details.
 */
import type { Tokens } from "./types";

export const API_URL: string =
  import.meta.env.VITE_API_URL || "http://localhost:8000/api/v1";

// ---------------------------------------------------------------- token storage
const ACCESS_KEY = "pt_access";
const REFRESH_KEY = "pt_refresh";

export const tokenStore = {
  get access() {
    return localStorage.getItem(ACCESS_KEY);
  },
  get refresh() {
    return localStorage.getItem(REFRESH_KEY);
  },
  save(t: Tokens) {
    localStorage.setItem(ACCESS_KEY, t.access_token);
    localStorage.setItem(REFRESH_KEY, t.refresh_token);
  },
  clear() {
    localStorage.removeItem(ACCESS_KEY);
    localStorage.removeItem(REFRESH_KEY);
  },
};

// Called when the session can't be saved (refresh failed). AuthContext sets this
// so it can forget the user and send them to the login page.
let onSessionExpired: () => void = () => {};
export function setSessionExpiredHandler(fn: () => void) {
  onSessionExpired = fn;
}

// ---------------------------------------------------------------- errors
export interface FieldError {
  field?: string;
  message: string;
}

export class ApiError extends Error {
  status: number;
  code?: string;
  details?: FieldError[] | unknown;

  constructor(status: number, body: unknown) {
    const err = (body as { error?: { code?: string; message?: string; details?: unknown } })?.error ?? {};
    super(err.message || `Request failed (${status})`);
    this.status = status;
    this.code = err.code;
    this.details = err.details;
  }
}

// ---------------------------------------------------------------- refresh
// If several requests expire at the same moment, they all wait for ONE refresh call.
// (The backend rotates refresh tokens, so two parallel refreshes would break the session.)
let refreshing: Promise<boolean> | null = null;

function refreshTokens(): Promise<boolean> {
  const refresh = tokenStore.refresh;
  if (!refresh) return Promise.resolve(false);
  refreshing ??= fetch(`${API_URL}/auth/refresh`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ refresh_token: refresh }),
  })
    .then(async (r) => {
      if (!r.ok) {
        tokenStore.clear();
        return false;
      }
      tokenStore.save((await r.json()) as Tokens); // always keep the NEW pair
      return true;
    })
    .catch(() => false)
    .finally(() => {
      refreshing = null;
    });
  return refreshing;
}

// ---------------------------------------------------------------- api()
interface Options {
  method?: "GET" | "POST" | "PATCH" | "DELETE";
  body?: unknown;
  auth?: boolean; // send the access token? (false for login/signup etc.)
}

export async function api<T = unknown>(path: string, opts: Options = {}, retry = true): Promise<T> {
  const { method = "GET", body, auth = true } = opts;
  const headers: Record<string, string> = {};
  if (body !== undefined) headers["content-type"] = "application/json";
  if (auth && tokenStore.access) headers.authorization = `Bearer ${tokenStore.access}`;

  let r: Response;
  try {
    r = await fetch(API_URL + path, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, {
      error: { message: "Can't reach the server. Is the backend running on port 8000?" },
    });
  }

  // Access token expired? Refresh once and try again.
  if (r.status === 401 && auth && retry && (await refreshTokens())) {
    return api<T>(path, opts, false);
  }

  const data = r.status === 204 ? null : await r.json().catch(() => null);
  if (!r.ok) {
    if (r.status === 401 && auth) {
      tokenStore.clear();
      onSessionExpired();
    }
    throw new ApiError(r.status, data);
  }
  return data as T;
}
