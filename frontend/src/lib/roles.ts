import type { Role } from "@/types";

// owner > admin > staff > viewer
const RANK: Record<Role, number> = { viewer: 1, staff: 2, admin: 3, owner: 4 };

/** Is `role` at least as powerful as `min`?  atLeast("owner", "admin") === true */
export function atLeast(role: Role | null | undefined, min: Role) {
  return !!role && RANK[role] >= RANK[min];
}

export const ROLE_LABEL: Record<Role, string> = { owner: "Owner", admin: "Admin", staff: "Staff", viewer: "Viewer" };
