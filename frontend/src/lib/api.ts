/**
 * The one way the frontend talks to the Python backend (papertrail/backend).
 * Set NEXT_PUBLIC_API_URL (e.g. http://localhost:8000). Leave it blank to run in demo-only mode.
 * The login token is kept in localStorage and sent as `Authorization: Bearer <token>`.
 */
export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "").replace(/\/$/, "");
export const isBackendConfigured = Boolean(API_URL);

const TOKEN_KEY = "papertrail-token";
export const getToken = () => (typeof window === "undefined" ? null : localStorage.getItem(TOKEN_KEY));
export const setToken = (t: string | null) => (t ? localStorage.setItem(TOKEN_KEY, t) : localStorage.removeItem(TOKEN_KEY));

export const authHeaders = (): Record<string, string> => {
  const t = getToken();
  return t ? { authorization: `Bearer ${t}` } : {};
};

/** fetch() against the backend, with the login token attached. `path` starts with /api/. */
export function api(path: string, init: RequestInit = {}) {
  return fetch(`${API_URL}${path}`, { ...init, headers: { ...authHeaders(), ...(init.headers as Record<string, string>) } });
}

/** POST JSON and return the parsed reply, throwing Error(message) on failure. */
export async function apiJson<T = unknown>(path: string, body: unknown): Promise<T> {
  let r: Response;
  try { r = await api(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) }); }
  catch { throw new Error("Can't reach the server. Check your connection and try again."); }
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || "Something went wrong. Please try again.");
  return j as T;
}
