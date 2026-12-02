import type { ReactNode } from "react";
import { Navigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import type { Role } from "../api/types";
import { atLeast } from "../utils";

/**
 * Shows its children only if the user's role is at least `min`.
 * - As a route wrapper, pass `redirect` to send others back to the overview.
 * - Inside a page, leave it out to simply hide a button or section.
 */
export function RoleGate({ min, redirect, children }: { min: Role; redirect?: boolean; children: ReactNode }) {
  const { me } = useAuth();
  if (atLeast(me?.role, min)) return <>{children}</>;
  return redirect ? <Navigate to="/" replace /> : null;
}
