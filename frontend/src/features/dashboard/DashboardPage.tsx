import { lazy, Suspense, type ReactNode } from "react";
import { ArrowRight, FilePlus2, Inbox } from "lucide-react";
import { Link } from "react-router-dom";
import { useBottlenecks, useByDepartment, useDashboardSummary, useMyDesk, useRecentActivity, useTrends, type BriefDoc } from "@/api/dashboard";
import { ApiErrorAlert } from "@/components/shared/ApiErrorAlert";
import { OverdueBadge, StatusBadge } from "@/components/shared/DocBadges";
import { PageHeader } from "@/components/shared/PageHeader";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { STATUSES, STATUS_LABEL } from "@/lib/documents";
import { formatRelative } from "@/lib/format";
import { atLeast } from "@/lib/roles";
import { cn } from "@/lib/utils";
import { useAuthStore } from "@/stores/auth";

// Charts pull in the Recharts library, so they load only when the dashboard needs them.
const TrendsChart = lazy(() => import("./Charts").then((m) => ({ default: m.TrendsChart })));
const DepartmentChart = lazy(() => import("./Charts").then((m) => ({ default: m.DepartmentChart })));

/** Colour strip on the left of each summary card. */
const CARD_ACCENT: Record<string, string> = {
  received: "border-l-status-received",
  in_review: "border-l-status-review",
  approved: "border-l-status-approved",
  rejected: "border-l-status-rejected",
  archived: "border-l-status-archived",
  overdue: "border-l-status-rejected",
  pending: "border-l-status-pending",
};

function SummaryCard({ label, value, to, accent }: { label: string; value: number | undefined; to: string; accent: string }) {
  return (
    <Link
      to={to}
      className={cn(
        "rounded-lg border border-l-4 bg-card p-4 shadow-sm transition-colors hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
        CARD_ACCENT[accent],
      )}
    >
      <p className="text-sm text-muted-foreground">{label}</p>
      {value === undefined ? <Skeleton className="mt-2 h-8 w-12" /> : <p className="mt-1 text-3xl font-bold">{value}</p>}
    </Link>
  );
}

function Panel({ title, children, loading }: { title: string; children: ReactNode; loading?: boolean }) {
  return (
    <Card>
      <CardHeader className="pb-3"><CardTitle className="text-base">{title}</CardTitle></CardHeader>
      <CardContent>{loading ? <div className="grid gap-2"><Skeleton className="h-5" /><Skeleton className="h-5" /><Skeleton className="h-5" /></div> : children}</CardContent>
    </Card>
  );
}

function DeskList({ title, viewAll, empty, items, count, link }: { title: string; viewAll: string; empty: string; items: BriefDoc[]; count: number; link?: string }) {
  return (
    <div className="grid min-w-0 grid-cols-[minmax(0,1fr)] gap-2">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold">{title} <span className="text-muted-foreground">({count})</span></h3>
        <Link to={viewAll} className="text-sm text-primary hover:underline">View all</Link>
      </div>
      {count === 0 ? (
        <p className="text-sm text-muted-foreground">{empty}</p>
      ) : (
        <ul className="grid grid-cols-[minmax(0,1fr)] gap-1">
          {items.map((d) => (
            <li key={d.id}>
              <Link to={link ?? `/documents/${d.id}`} className="flex items-center gap-2 rounded px-1 py-1 text-sm hover:bg-accent">
                <span className="shrink-0 whitespace-nowrap font-mono text-xs">{d.tracking_number}</span>
                <span className="min-w-0 truncate">{d.title}</span>
                <span className="ml-auto shrink-0">{d.is_overdue ? <OverdueBadge /> : <StatusBadge status={d.status} />}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

const ChartFallback = () => <Skeleton className="h-60" />;

export default function DashboardPage() {
  const user = useAuthStore((s) => s.user);
  const isAdmin = atLeast(user?.role, "admin");
  const canCreate = atLeast(user?.role, "staff");
  const summary = useDashboardSummary();
  const desk = useMyDesk();
  const trends = useTrends();
  const byDept = useByDepartment();
  const bottlenecks = useBottlenecks(isAdmin);
  const activity = useRecentActivity(isAdmin);
  const s = summary.data;
  const firstName = user?.full_name.split(" ")[0] ?? "";
  // The backend caches the summary for 60 seconds, so also check "My desk" (not cached)
  // before saying there are no documents.
  const isEmpty = !!s && s.total === 0 && desk.data?.holding === 0;

  return (
    <>
      <PageHeader
        title={`Hello, ${firstName}`}
        description={isAdmin ? "Where your organization's documents are right now." : "Documents in your department right now."}
        actions={canCreate && <Button asChild><Link to="/documents/new"><FilePlus2 /> New document</Link></Button>}
      />
      <ApiErrorAlert error={summary.error} />

      {isEmpty ? (
        <Card className="mb-6">
          <CardContent className="grid justify-items-center gap-3 p-10 text-center">
            <FilePlus2 className="size-10 text-muted-foreground" aria-hidden="true" />
            <p className="text-lg font-semibold">No documents yet — create your first one</p>
            <p className="max-w-md text-sm text-muted-foreground">Register a paper document to get its tracking number. Then pass it on and see where it is at any time.</p>
            {canCreate && <Button asChild><Link to="/documents/new">Create a document</Link></Button>}
          </CardContent>
        </Card>
      ) : (
        <section aria-label="Summary" className="mb-6 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-7">
          {STATUSES.map((st) => (
            <SummaryCard key={st} label={STATUS_LABEL[st]} value={s?.by_status[st]} to={`/documents?status=${st}`} accent={st} />
          ))}
          <SummaryCard label="Overdue" value={s?.overdue} to="/documents?overdue=true" accent="overdue" />
          <SummaryCard label="Pending for me" value={desk.data?.pending_for_me} to="/inbox" accent="pending" />
        </section>
      )}

      <div className="grid grid-cols-[minmax(0,1fr)] gap-6 lg:grid-cols-2">
        <Panel title="My desk" loading={desk.isLoading}>
          {desk.data && (
            <div className="grid grid-cols-[minmax(0,1fr)] gap-5">
              <DeskList title="Documents I hold" viewAll="/documents?held_by_me=true" empty="You don't hold any documents." items={desk.data.holding_items} count={desk.data.holding} />
              <DeskList title="Waiting for my confirmation" viewAll="/inbox" link="/inbox" empty="Nothing is waiting for you." items={desk.data.pending_items} count={desk.data.pending_for_me} />
              <DeskList title="My overdue documents" viewAll="/documents?held_by_me=true&overdue=true" empty="Nothing overdue. Well done!" items={desk.data.overdue_items} count={desk.data.my_overdue} />
            </div>
          )}
        </Panel>

        <Panel title="Created vs completed (last 30 days)" loading={trends.isLoading}>
          {trends.data && (
            <>
              <p className="mb-2 text-sm text-muted-foreground">{trends.data.total_created} created · {trends.data.total_completed} completed</p>
              <Suspense fallback={<ChartFallback />}><TrendsChart data={trends.data} /></Suspense>
            </>
          )}
        </Panel>

        <Panel title="By department" loading={byDept.isLoading}>
          {byDept.data?.length ? (
            <Suspense fallback={<ChartFallback />}><DepartmentChart data={byDept.data} /></Suspense>
          ) : (
            <p className="text-sm text-muted-foreground">No departments yet.{isAdmin && <> <Link to="/departments" className="text-primary hover:underline">Add one</Link></>}</p>
          )}
        </Panel>

        {isAdmin && (
          <Panel title="Bottlenecks — held longest" loading={bottlenecks.isLoading}>
            {bottlenecks.data?.longest_held.length ? (
              <ul className="grid gap-2 text-sm">
                {bottlenecks.data.longest_held.map((b) => (
                  <li key={b.document_id}>
                    <Link to={`/documents/${b.document_id}`} className="flex flex-wrap items-center gap-x-2 rounded px-1 py-1 hover:bg-accent">
                      <span className="whitespace-nowrap font-mono text-xs">{b.tracking_number}</span>
                      <span className="min-w-0 flex-1 truncate">{b.title}</span>
                      <span className="text-muted-foreground">{b.holder_name ?? "—"}</span>
                      <span className="font-semibold">{b.held_for}</span>
                      {b.is_overdue && <OverdueBadge />}
                    </Link>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-muted-foreground">No active documents.</p>
            )}
          </Panel>
        )}

        {isAdmin && (
          <Panel title="Recent activity" loading={activity.isLoading}>
            {activity.data?.length ? (
              <ul className="grid gap-2 text-sm">
                {activity.data.map((a) => (
                  <li key={a.id} className="flex flex-wrap gap-x-2">
                    <span className="font-medium">{a.user_name ?? "System"}</span>
                    <span className="font-mono text-xs text-muted-foreground">{a.action}</span>
                    <span className="ml-auto text-xs text-muted-foreground">{formatRelative(a.created_at)}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-muted-foreground">Nothing has happened yet.</p>
            )}
          </Panel>
        )}
      </div>

      {s && s.total > 0 && (
        <p className="mt-6 text-sm">
          <Link to="/documents" className="inline-flex items-center gap-1 text-primary hover:underline">
            See all {s.total} documents <ArrowRight className="size-4" />
          </Link>
          {desk.data && desk.data.pending_for_me > 0 && (
            <Link to="/inbox" className="ml-4 inline-flex items-center gap-1 text-status-pending hover:underline"><Inbox className="size-4" /> {desk.data.pending_for_me} waiting for you</Link>
          )}
        </p>
      )}
    </>
  );
}
