import { Skeleton } from "@/components/ui/skeleton";

/** Grey placeholder shapes shown while a page's code or data is loading. */
export function PageLoader() {
  return (
    <div className="space-y-4 p-4 md:p-8" aria-busy="true" aria-label="Loading">
      <Skeleton className="h-8 w-48" />
      <Skeleton className="h-4 w-72 max-w-full" />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <Skeleton className="h-28" />
        <Skeleton className="h-28" />
        <Skeleton className="h-28" />
      </div>
    </div>
  );
}

/** Full-screen version, used while we check if you're still signed in. */
export function FullPageLoader() {
  return (
    <div className="grid min-h-dvh place-items-center" aria-busy="true">
      <div className="flex flex-col items-center gap-3 text-sm text-muted-foreground">
        <div className="size-8 animate-spin rounded-full border-2 border-primary border-t-transparent" aria-hidden="true" />
        Loading…
      </div>
    </div>
  );
}
