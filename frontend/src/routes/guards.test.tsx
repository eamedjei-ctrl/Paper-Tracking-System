// Tests for the route guards: who gets in, who gets redirected.
import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it } from "vitest";
import { useAuthStore } from "@/stores/auth";
import type { Me, Role } from "@/types";
import { GuestOnly, RequireAuth, RequireRole } from "./guards";

function signInAs(role: Role) {
  useAuthStore.setState({ status: "signedIn", accessToken: "x", user: { role, is_superadmin: false } as Me });
}

function renderAt(path: string) {
  render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/login" element={<p>login page</p>} />
        <Route path="/dashboard" element={<p>dashboard</p>} />
        <Route element={<GuestOnly />}>
          <Route path="/signup" element={<p>signup page</p>} />
        </Route>
        <Route element={<RequireAuth />}>
          <Route element={<RequireRole min="admin" />}>
            <Route path="/users" element={<p>users page</p>} />
          </Route>
        </Route>
      </Routes>
    </MemoryRouter>,
  );
}

beforeEach(() => useAuthStore.setState({ status: "signedOut", user: null, accessToken: null }));

describe("route guards", () => {
  it("sends signed-out visitors to /login", () => {
    renderAt("/users");
    expect(screen.getByText("login page")).toBeInTheDocument();
  });

  it("lets admins and owners into admin pages", () => {
    signInAs("admin");
    renderAt("/users");
    expect(screen.getByText("users page")).toBeInTheDocument();
  });

  it.each<Role>(["staff", "viewer"])("sends %s users back to the dashboard", (role) => {
    signInAs(role);
    renderAt("/users");
    expect(screen.getByText("dashboard")).toBeInTheDocument();
  });

  it("keeps signed-in users away from the signup page", () => {
    signInAs("staff");
    renderAt("/signup");
    expect(screen.getByText("dashboard")).toBeInTheDocument();
  });
});
