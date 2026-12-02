// Tests for the token-refresh logic in the Axios client.
// We replace Axios' network layer ("adapter") with a fake server so no backend is needed.
import { AxiosError, type AxiosAdapter, type InternalAxiosRequestConfig } from "axios";
import { beforeEach, describe, expect, it } from "vitest";
import { useAuthStore } from "@/stores/auth";
import { api, refreshAccessToken, refreshClient } from "./client";
import { ApiError } from "./errors";

const calls: string[] = [];

/**
 * A tiny fake backend: /auth/refresh succeeds only when the CSRF header matches the pt_csrf cookie
 * (like the real cookie mode); /things needs the "new-access" token.
 */
function fakeServer(): AxiosAdapter {
  return async (config: InternalAxiosRequestConfig) => {
    const url = config.url ?? "";
    const auth = String(config.headers?.Authorization ?? "");
    calls.push(`${config.method?.toUpperCase()} ${url} ${auth}`);
    const reply = (status: number, data: unknown) => {
      const res = { status, data, statusText: "", headers: {}, config };
      if (status >= 400) {
        throw new AxiosError("fail", String(status), config, null, res);
      }
      return res;
    };
    if (url === "/auth/refresh") {
      return config.headers?.["X-CSRF-Token"] === "good-csrf"
        ? reply(200, { access_token: "new-access", refresh_token: "next-refresh", token_type: "bearer", expires_in: 900 })
        : reply(401, { error: { code: "invalid_token", message: "Session expired" } });
    }
    if (auth === "Bearer new-access") return reply(200, { ok: true });
    return reply(401, { error: { code: "token_expired", message: "Token expired" } });
  };
}

beforeEach(() => {
  calls.length = 0;
  document.cookie = "pt_csrf=; expires=Thu, 01 Jan 1970 00:00:00 GMT";
  useAuthStore.setState({ accessToken: "old-access", user: null, status: "signedIn" });
  const adapter = fakeServer();
  api.defaults.adapter = adapter;
  refreshClient.defaults.adapter = adapter; // the refresh call uses its own client

});

describe("API client token refresh", () => {
  it("refreshes once on 401 (sending the CSRF header), saves the new token, and retries", async () => {
    document.cookie = "pt_csrf=good-csrf";
    const res = await api.get("/things");
    expect(res.data).toEqual({ ok: true });
    expect(useAuthStore.getState().accessToken).toBe("new-access");
    expect(calls.filter((c) => c.includes("/auth/refresh"))).toHaveLength(1);
  });

  it("shares one refresh between requests that fail at the same time", async () => {
    document.cookie = "pt_csrf=good-csrf";
    await Promise.all([api.get("/things"), api.get("/things"), api.get("/things")]);
    expect(calls.filter((c) => c.includes("/auth/refresh"))).toHaveLength(1);
  });

  it("signs the user out when the refresh fails", async () => {
    document.cookie = "pt_csrf=wrong";
    await expect(api.get("/things")).rejects.toBeInstanceOf(ApiError);
    expect(useAuthStore.getState().status).toBe("signedOut");
    expect(useAuthStore.getState().accessToken).toBeNull();
  });

  it("returns null from refreshAccessToken when there is no session", async () => {
    expect(await refreshAccessToken()).toBeNull();
  });
});
