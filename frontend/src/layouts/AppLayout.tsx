/*
 * Frame for signed-in pages.
 *  - Desktop (md and up): sidebar on the left with the menu.
 *  - Phone: header on top, and a bottom bar with the main pages plus "More".
 * The header shows the organization's logo and name.
 */
import { Suspense } from "react";
import { MoreHorizontal } from "lucide-react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { usePendingForMeCount } from "@/api/dashboard";
import { GlobalSearch } from "@/components/shared/GlobalSearch";
import { Logo } from "@/components/shared/Logo";
import { NotificationBell } from "@/components/shared/NotificationBell";
import { TrialBanner } from "@/components/shared/TrialBanner";
import { UpgradeDialog } from "@/components/shared/UpgradeDialog";
import { PageLoader } from "@/components/shared/PageLoader";
import { ThemeToggle } from "@/components/shared/ThemeToggle";
import { UserMenu } from "@/components/shared/UserMenu";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useVisibleNav } from "@/hooks/useVisibleNav";
import { cn } from "@/lib/utils";
import { useAuthStore } from "@/stores/auth";

function OrgBadge() {
  const org = useAuthStore((s) => s.user?.organization);
  if (!org) return null;
  return (
    <div className="flex min-w-0 items-center gap-2">
      {org.logo_url ? (
        <img src={org.logo_url} alt="" className="size-8 rounded-md object-cover" />
      ) : (
        <span className="grid size-8 shrink-0 place-items-center rounded-md bg-secondary text-sm font-bold" aria-hidden="true">
          {org.name.charAt(0).toUpperCase()}
        </span>
      )}
      <span className="truncate font-semibold">{org.name}</span>
    </div>
  );
}

export function AppLayout() {
  const items = useVisibleNav();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const mobileMain = items.filter((n) => n.mobile);
  const mobileMore = items.filter((n) => !n.mobile);
  const moreActive = mobileMore.some((n) => pathname.startsWith(n.to));
  const { data: pendingCount = 0 } = usePendingForMeCount();
  // Small purple count next to "Inbox".
  const countFor = (to: string) =>
    to === "/inbox" && pendingCount > 0 ? (
      <span className="ml-auto rounded-full bg-status-pending px-1.5 text-[11px] font-bold leading-5 text-white" aria-label={`${pendingCount} waiting`}>
        {pendingCount}
      </span>
    ) : null;

  return (
    <div className="min-h-dvh md:grid md:grid-cols-[240px_minmax(0,1fr)]">
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-background focus:p-2">
        Skip to content
      </a>

      {/* ---------- Desktop sidebar ---------- */}
      <aside className="sticky top-0 hidden h-dvh flex-col gap-6 border-r bg-card px-3 py-4 md:flex">
        <div className="px-2"><Logo /></div>
        <nav aria-label="Main" className="grid gap-1">
          {items.filter((n) => !n.hideInSidebar).map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                cn(
                  "flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                  isActive && "bg-accent text-accent-foreground",
                )
              }
            >
              <Icon className="size-4" aria-hidden="true" />
              {label}
              {countFor(to)}
            </NavLink>
          ))}
        </nav>
      </aside>

      <div className="flex min-w-0 flex-col">
        {/* ---------- Header (all sizes) ---------- */}
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between gap-2 border-b bg-background/95 px-4 backdrop-blur md:px-8">
          <OrgBadge />
          <GlobalSearch />
          <div className="flex items-center gap-1">
            <NotificationBell />
            <ThemeToggle />
            <UserMenu />
          </div>
        </header>

        <TrialBanner />
        <main id="main" className="flex-1 px-4 py-6 pb-24 md:px-8 md:pb-8">
          <Suspense fallback={<PageLoader />}>
            <Outlet />
          </Suspense>
        </main>
      </div>

      {/* ---------- Phone bottom bar ---------- */}
      <nav aria-label="Main" className="fixed inset-x-0 bottom-0 z-30 grid grid-cols-5 border-t bg-background/95 pb-[env(safe-area-inset-bottom)] backdrop-blur md:hidden">
        {mobileMain.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) =>
              cn("flex flex-col items-center gap-1 py-2 text-[11px] font-medium text-muted-foreground", isActive && "text-primary")
            }
          >
            <span className="relative">
              <Icon className="size-5" aria-hidden="true" />
              {to === "/inbox" && pendingCount > 0 && (
                <span className="absolute -right-2 -top-1 rounded-full bg-status-pending px-1 text-[10px] font-bold leading-4 text-white">{pendingCount}</span>
              )}
            </span>
            {label}
          </NavLink>
        ))}
        <DropdownMenu>
          <DropdownMenuTrigger
            className={cn("flex flex-col items-center gap-1 py-2 text-[11px] font-medium text-muted-foreground", moreActive && "text-primary")}
          >
            <MoreHorizontal className="size-5" aria-hidden="true" />
            More
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" side="top" className="w-56">
            {mobileMore.map(({ to, label, icon: Icon }) => (
              <DropdownMenuItem key={to} onSelect={() => navigate(to)}>
                <Icon /> {label}
              </DropdownMenuItem>
            ))}
          </DropdownMenuContent>
        </DropdownMenu>
      </nav>
      <UpgradeDialog />
    </div>
  );
}
