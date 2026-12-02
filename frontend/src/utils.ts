// Small helpers shared by several pages.
import type { Organization, Role } from "./api/types";

export const ROLES: Role[] = ["owner", "admin", "staff", "viewer"];
const RANK: Record<Role, number> = { viewer: 1, staff: 2, admin: 3, owner: 4 };

/** Is `role` at least as powerful as `min`? e.g. atLeast("owner", "admin") === true */
export const atLeast = (role: Role | undefined, min: Role) => !!role && RANK[role] >= RANK[min];

export const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

export const fmtDate = (d: string | null | undefined) =>
  d ? new Date(d).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" }) : "—";

export const fmtDateTime = (d: string | null | undefined) =>
  d ? new Date(d).toLocaleString(undefined, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : "Never";

export type BadgeColor = "green" | "amber" | "red" | "";

/** Turn trial_ends_at into a label like "Trial · 9 days left". */
export function trialInfo(org: Organization): { label: string; color: BadgeColor; days?: number } {
  if (!org.trial_ends_at) return { label: "Active", color: "green" };
  const days = Math.ceil((new Date(org.trial_ends_at).getTime() - Date.now()) / 86_400_000);
  if (days <= 0) return { label: "Trial ended", color: "red", days: 0 };
  return { label: `Trial · ${days} day${days === 1 ? "" : "s"} left`, color: days <= 3 ? "amber" : "green", days };
}
