// Helpers for tests: render a component inside a router + a fresh data cache, signed in as `role`.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import type { ReactNode } from "react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { useAuthStore } from "@/stores/auth";
import type { Me, Role } from "@/types";

export function signInAs(role: Role) {
  useAuthStore.setState({
    status: "signedIn",
    accessToken: "x",
    user: { id: "me", full_name: "Ama Mensah", role, is_superadmin: false, department_id: null, organization: { name: "Kido" } } as unknown as Me,
  });
}

/** Shows the current URL so tests can check it. */
function LocationProbe() {
  const loc = useLocation();
  return <output data-testid="location">{loc.pathname + loc.search}</output>;
}

export function renderPage(ui: ReactNode, opts: { path?: string; url?: string } = {}) {
  const path = opts.path ?? "/";
  const url = opts.url ?? path;
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[url]}>
        <Routes>
          <Route path={path} element={ui} />
          <Route path="*" element={<p>other page</p>} />
        </Routes>
        <LocationProbe />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}
