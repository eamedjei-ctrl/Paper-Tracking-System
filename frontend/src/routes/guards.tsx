/*
 * Route guards: decide who may open a page.
 *  - <RequireAuth>   signed-in users only (others go to /login, and come back afterwards)
 *  - <RequireRole>   at least this role (others go to the dashboard)
 *  - <RequireSuperadmin> platform staff only
 *  - <GuestOnly>     signed-OUT users only (login/signup); signed-in users go to the dashboard
 * The backend checks everything again — these only keep the interface tidy.
 */
import { Navigate, Outlet, useLocation } from "react-router-dom";
import { FullPageLoader } from "@/components/shared/PageLoader";
import { atLeast } from "@/lib/roles";
import { useAuthStore } from "@/stores/auth";
import type { Role } from "@/types";

export function RequireAuth() {
  const status = useAuthStore((s) => s.status);
  const location = useLocation();
  if (status === "loading") return <FullPageLoader />;
  if (status === "signedOut") return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  return <Outlet />;
}

export function RequireRole({ min }: { min: Role }) {
  const role = useAuthStore((s) => s.user?.role);
  if (!atLeast(role, min)) return <Navigate to="/dashboard" replace />;
  return <Outlet />;
}

export function RequireSuperadmin() {
  const isSuper = useAuthStore((s) => s.user?.is_superadmin);
  if (!isSuper) return <Navigate to="/dashboard" replace />;
  return <Outlet />;
}

export function GuestOnly() {
  const status = useAuthStore((s) => s.status);
  if (status === "loading") return <FullPageLoader />;
  if (status === "signedIn") return <Navigate to="/dashboard" replace />;
  return <Outlet />;
}
