// Frame for signed-out pages (landing, login, signup, tracking): simple header, centered content.
import { Suspense } from "react";
import { Link, Outlet } from "react-router-dom";
import { Logo } from "@/components/shared/Logo";
import { FullPageLoader } from "@/components/shared/PageLoader";
import { ThemeToggle } from "@/components/shared/ThemeToggle";

export function PublicLayout() {
  return (
    <div className="flex min-h-dvh flex-col">
      <header className="container flex h-16 items-center justify-between">
        <Link to="/" className="rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring" aria-label="Paper Tracker home">
          <Logo />
        </Link>
        <ThemeToggle />
      </header>
      <main className="flex flex-1 flex-col">
        <Suspense fallback={<FullPageLoader />}>
          <Outlet />
        </Suspense>
      </main>
      <footer className="container py-6 text-center text-xs text-muted-foreground">
        © {new Date().getFullYear()} Paper Tracker · Made for organizations in Ghana
      </footer>
    </div>
  );
}
