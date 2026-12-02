import { cn } from "@/lib/utils";

/** The Paper Tracker mark (a sheet of paper). Pass `withName` to show the product name. */
export function Logo({ withName = true, className }: { withName?: boolean; className?: string }) {
  return (
    <span className={cn("flex items-center gap-2 font-bold text-foreground", className)}>
      <span className="grid size-8 place-items-center rounded-lg bg-primary text-primary-foreground" aria-hidden="true">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none">
          <path d="M6 3h8l4 4v14H6z" fill="currentColor" />
          <path d="M9 12h6M9 15h4" stroke="hsl(var(--primary))" strokeWidth="1.6" strokeLinecap="round" />
        </svg>
      </span>
      {withName && <span className="text-lg">Paper Tracker</span>}
    </span>
  );
}
