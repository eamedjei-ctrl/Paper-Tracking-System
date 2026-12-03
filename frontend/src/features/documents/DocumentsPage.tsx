import { useEffect, useState } from "react";
import { ChevronLeft, ChevronRight, Download, FilePlus2, FileSearch, SlidersHorizontal, X } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { useDocuments } from "@/api/documents";
import { useNames } from "@/api/lookups";
import { ApiErrorAlert } from "@/components/shared/ApiErrorAlert";
import { OverdueBadge, PendingBadge, PriorityText, StatusBadge } from "@/components/shared/DocBadges";
import { PageHeader } from "@/components/shared/PageHeader";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Dialog, DialogDescription, DialogHeader, DialogTitle, DialogTrigger, SheetContent } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native";
import { Skeleton } from "@/components/ui/skeleton";
import { PAGE_SIZES, PRIORITY_LABEL, SORTS, STATUS_LABEL } from "@/lib/documents";
import { formatDate, formatRelative } from "@/lib/format";
import { atLeast } from "@/lib/roles";
import { cn } from "@/lib/utils";
import { useAuthStore } from "@/stores/auth";
import type { DocStatus, Priority } from "@/types";
import { exportDocumentsCsv } from "./exportCsv";
import { FilterPanel } from "./FilterPanel";
import { FLAG_FILTERS, useDocumentFilters } from "./useDocumentFilters";

export default function DocumentsPage() {
  const role = useAuthStore((s) => s.user?.role);
  const canCreate = atLeast(role, "staff"); // viewers can't create documents
  const isAdmin = atLeast(role, "admin");
  const filters = useDocumentFilters();
  const { q, statuses, single, flags, sort, page, size, update, clearAll, apiParams, activeCount } = filters;
  const { data, isLoading, isFetching, error } = useDocuments(apiParams);
  const { deptName, personName, departments, people } = useNames();
  const navigate = useNavigate();
  const [exporting, setExporting] = useState(false);

  // Search box: wait until typing pauses before updating the URL.
  const [search, setSearch] = useState(q);
  useEffect(() => setSearch(q), [q]);
  useEffect(() => {
    if (search === q) return;
    const t = setTimeout(() => update({ q: search.trim() }), 350);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [search]);

  const pages = data ? Math.max(1, Math.ceil(data.total / size)) : 1;

  // Removable "chips" for each active filter.
  const chips: { key: string; label: string; remove: () => void }[] = [
    ...(q ? [{ key: "q", label: `“${q}”`, remove: () => update({ q: null }) }] : []),
    ...statuses.map((s) => ({ key: `status-${s}`, label: STATUS_LABEL[s as DocStatus] ?? s, remove: () => filters.toggleStatus(s) })),
    ...(single.priority ? [{ key: "priority", label: `Priority: ${PRIORITY_LABEL[single.priority as Priority] ?? single.priority}`, remove: () => update({ priority: null }) }] : []),
    ...(single.department_id ? [{ key: "dept", label: `Dept: ${departments.find((d) => d.id === single.department_id)?.name ?? "…"}`, remove: () => update({ department_id: null }) }] : []),
    ...(single.holder_id ? [{ key: "holder", label: `Holder: ${people.find((p) => p.id === single.holder_id)?.full_name ?? "…"}`, remove: () => update({ holder_id: null }) }] : []),
    ...(single.document_type ? [{ key: "type", label: `Type: ${single.document_type}`, remove: () => update({ document_type: null }) }] : []),
    ...(single.created_from || single.created_to ? [{ key: "created", label: `Created ${single.created_from || "…"} – ${single.created_to || "…"}`, remove: () => update({ created_from: null, created_to: null }) }] : []),
    ...(single.due_from || single.due_to ? [{ key: "due", label: `Due ${single.due_from || "…"} – ${single.due_to || "…"}`, remove: () => update({ due_from: null, due_to: null }) }] : []),
    ...FLAG_FILTERS.filter((f) => flags[f.key]).map((f) => ({ key: f.key, label: f.label, remove: () => update({ [f.key]: false }) })),
  ];

  const onExport = async () => {
    setExporting(true);
    try {
      const n = await exportDocumentsCsv(apiParams, { person: personName, dept: deptName });
      toast.success(`Exported ${n} document${n === 1 ? "" : "s"}`);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Export failed");
    } finally {
      setExporting(false);
    }
  };

  const open = (id: string) => navigate(`/documents/${id}`);

  return (
    <>
      <PageHeader
        title="Documents"
        description={data ? `${data.total} document${data.total === 1 ? "" : "s"}${chips.length ? " match" : ""}` : "Loading…"}
        actions={
          <div className="flex gap-2">
            {isAdmin && (
              <Button variant="outline" onClick={onExport} disabled={exporting || !data?.total}>
                <Download /> {exporting ? "Exporting…" : "Export CSV"}
              </Button>
            )}
            {canCreate && (
              <Button asChild><Link to="/documents/new"><FilePlus2 /> New document</Link></Button>
            )}
          </div>
        }
      />

      {/* ---------- Search, filters, sort ---------- */}
      <div className="mb-3 flex flex-wrap gap-2">
        <Input
          type="search"
          placeholder="Search title, tracking number or description"
          aria-label="Search documents"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="min-w-0 flex-1 basis-60"
        />
        <Dialog>
          <DialogTrigger asChild>
            <Button variant="outline">
              <SlidersHorizontal /> Filters{activeCount > 0 && <span className="rounded-full bg-primary px-1.5 text-xs text-primary-foreground">{activeCount}</span>}
            </Button>
          </DialogTrigger>
          <SheetContent>
            <DialogHeader>
              <DialogTitle>Filters</DialogTitle>
              <DialogDescription>Results update as you choose.</DialogDescription>
            </DialogHeader>
            <FilterPanel filters={filters} />
            {activeCount > 0 && <Button variant="outline" onClick={clearAll}>Clear all</Button>}
          </SheetContent>
        </Dialog>
        <NativeSelect aria-label="Sort" value={sort} onChange={(e) => update({ sort: e.target.value })} className="w-auto">
          {SORTS.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
        </NativeSelect>
      </div>

      {chips.length > 0 && (
        <div className="mb-4 flex flex-wrap items-center gap-2" aria-label="Active filters">
          {chips.map((c) => (
            <button
              key={c.key}
              onClick={c.remove}
              className="inline-flex items-center gap-1 rounded-full border bg-secondary px-3 py-1 text-xs font-medium hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              aria-label={`Remove filter ${c.label}`}
            >
              {c.label} <X className="size-3" aria-hidden="true" />
            </button>
          ))}
          <button onClick={clearAll} className="text-xs font-medium text-primary hover:underline">Clear all</button>
        </div>
      )}

      <ApiErrorAlert error={error} />

      {/* ---------- Results ---------- */}
      {isLoading ? (
        <div className="grid gap-2">{Array.from({ length: 6 }, (_, i) => <Skeleton key={i} className="h-14" />)}</div>
      ) : data && data.items.length === 0 ? (
        <Card className="grid justify-items-center gap-3 p-10 text-center">
          <FileSearch className="size-10 text-muted-foreground" aria-hidden="true" />
          {chips.length ? (
            <>
              <p className="font-semibold">No documents match these filters</p>
              <Button variant="outline" onClick={clearAll}>Clear all filters</Button>
            </>
          ) : (
            <>
              <p className="font-semibold">No documents yet — create your first one</p>
              {canCreate && <Button asChild><Link to="/documents/new">Create a document</Link></Button>}
            </>
          )}
        </Card>
      ) : data ? (
        <div className={cn("transition-opacity", isFetching && "opacity-60")}>
          {/* Desktop table */}
          <Card className="hidden overflow-x-auto md:block">
            <table className="w-full text-sm">
              <thead className="border-b text-left text-xs uppercase tracking-wide text-muted-foreground">
                <tr>
                  <th className="px-4 py-3 font-semibold">Tracking no.</th>
                  <th className="px-4 py-3 font-semibold">Title</th>
                  <th className="px-4 py-3 font-semibold">Status</th>
                  <th className="px-4 py-3 font-semibold">Priority</th>
                  <th className="px-4 py-3 font-semibold">Holder</th>
                  <th className="px-4 py-3 font-semibold">Department</th>
                  <th className="px-4 py-3 font-semibold">Due</th>
                  <th className="px-4 py-3 font-semibold">Updated</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((d) => (
                  <tr key={d.id} className="cursor-pointer border-b last:border-0 hover:bg-accent/50" onClick={() => open(d.id)}>
                    <td className="whitespace-nowrap px-4 py-3 font-mono text-xs">
                      <Link to={`/documents/${d.id}`} className="font-semibold text-primary hover:underline" onClick={(e) => e.stopPropagation()}>
                        {d.tracking_number}
                      </Link>
                    </td>
                    <td className="max-w-xs px-4 py-3">
                      <span className="line-clamp-2">{d.title}</span>
                      {d.pending_movement_id && <PendingBadge />}
                    </td>
                    <td className="px-4 py-3"><StatusBadge status={d.status} /></td>
                    <td className="px-4 py-3"><PriorityText priority={d.priority} /></td>
                    <td className="whitespace-nowrap px-4 py-3">{personName(d.current_holder_id)}</td>
                    <td className="whitespace-nowrap px-4 py-3">{deptName(d.current_department_id)}</td>
                    <td className={cn("whitespace-nowrap px-4 py-3", d.is_overdue && "font-medium text-status-rejected")}>
                      {d.due_date ? formatDate(d.due_date) : "—"} {d.is_overdue && <OverdueBadge />}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-muted-foreground">{formatRelative(d.updated_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>

          {/* Phone cards */}
          <ul className="grid gap-3 md:hidden">
            {data.items.map((d) => (
              <li key={d.id}>
                <Link to={`/documents/${d.id}`} className="block rounded-lg border bg-card p-4 shadow-sm active:bg-accent">
                  <div className="flex items-start justify-between gap-2">
                    <span className="font-mono text-xs font-semibold text-primary">{d.tracking_number}</span>
                    <StatusBadge status={d.status} />
                  </div>
                  <p className="mt-1 font-medium">{d.title}</p>
                  <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
                    <span>{personName(d.current_holder_id)}</span>
                    <span>{deptName(d.current_department_id)}</span>
                    <PriorityText priority={d.priority} />
                    {d.due_date && <span className={cn(d.is_overdue && "text-status-rejected")}>Due {formatDate(d.due_date)}</span>}
                    {d.is_overdue && <OverdueBadge />}
                    {d.pending_movement_id && <PendingBadge />}
                  </div>
                </Link>
              </li>
            ))}
          </ul>

          {/* Pagination */}
          <nav aria-label="Pages" className="mt-4 flex flex-wrap items-center justify-between gap-3 text-sm">
            <label className="flex items-center gap-2">
              Show
              <NativeSelect value={size} onChange={(e) => update({ size: Number(e.target.value) })} className="h-9 w-auto">
                {PAGE_SIZES.map((n) => <option key={n} value={n}>{n}</option>)}
              </NativeSelect>
              per page
            </label>
            <div className="flex items-center gap-2">
              <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => update({ page: page - 1 })} aria-label="Previous page">
                <ChevronLeft />
              </Button>
              <span>Page {page} of {pages}</span>
              <Button variant="outline" size="sm" disabled={page >= pages} onClick={() => update({ page: page + 1 })} aria-label="Next page">
                <ChevronRight />
              </Button>
            </div>
          </nav>
        </div>
      ) : null}
    </>
  );
}
