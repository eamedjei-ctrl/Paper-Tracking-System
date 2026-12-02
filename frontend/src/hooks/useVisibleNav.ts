import { atLeast } from "@/lib/roles";
import { NAV } from "@/routes/nav";
import { useAuthStore } from "@/stores/auth";

/** The menu items the signed-in user's role is allowed to see. */
export function useVisibleNav() {
  const role = useAuthStore((s) => s.user?.role);
  return NAV.filter((n) => !n.min || atLeast(role, n.min));
}
