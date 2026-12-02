// Frame for the platform owner's /admin pages (superadmins only).
import { Suspense } from "react";
import { ArrowLeft } from "lucide-react";
import { Link, Outlet } from "react-router-dom";
import { Logo } from "@/components/shared/Logo";
import { PageLoader } from "@/components/shared/PageLoader";
import { ThemeToggle } from "@/components/shared/ThemeToggle";
import { UserMenu } from "@/components/shared/UserMenu";
import { Badge } from "@/components/ui/badge";

export function AdminLayout() {
  return (
    <div className="min-h-dvh">
      <header className="sticky top-0 z-30 flex h-14 items-center justify-between gap-2 border-b bg-background/95 px-4 backdrop-blur md:px-8">
        <div className="flex items-center gap-3">
          <Logo withName={false} />
          <span className="font-semibold">Platform admin</span>
          <Badge variant="secondary">Superadmin</Badge>
        </div>
        <div className="flex items-center gap-1">
          <Link to="/dashboard" className="hidden items-center gap-1 text-sm text-muted-foreground hover:text-foreground sm:flex">
            <ArrowLeft className="size-4" /> Back to app
          </Link>
          <ThemeToggle />
          <UserMenu />
        </div>
      </header>
      <main id="main" className="px-4 py-6 md:px-8">
        <Suspense fallback={<PageLoader />}>
          <Outlet />
        </Suspense>
      </main>
    </div>
  );
}
