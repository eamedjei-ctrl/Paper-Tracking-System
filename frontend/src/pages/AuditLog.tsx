/* Audit log (admins and owners): who did what, and when. */
import { useEffect, useState } from "react";
import { api } from "../api/client";
import { describeDetails, type AuditEntry } from "../api/movements";
import type { Page } from "../api/types";
import { FormError } from "../components/FormError";
import { useLookups } from "../components/useLookups";
import { fmtDateTime } from "../utils";

const PAGE_SIZE = 50;

export default function AuditLog() {
  const { users } = useLookups();
  const [filters, setFilters] = useState({ user_id: "", action: "", entity_type: "", date_from: "", date_to: "" });
  const [page, setPage] = useState(1);
  const [data, setData] = useState<Page<AuditEntry> | null>(null);
  const [error, setError] = useState<unknown>(null);

  useEffect(() => {
    const q = new URLSearchParams({ page: String(page), size: String(PAGE_SIZE) });
    for (const [k, v] of Object.entries(filters)) if (v.trim()) q.set(k, v.trim());
    setError(null);
    const t = setTimeout(() => api<Page<AuditEntry>>(`/audit-logs?${q}`).then(setData).catch(setError), 250);
    return () => clearTimeout(t);
  }, [filters, page]);

  const change = (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => {
    setFilters({ ...filters, [e.target.name]: e.target.value });
    setPage(1);
  };
  const pages = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 1;

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Audit log</h1>
          <p>Every important action in your organization. Entries can't be edited or deleted.</p>
        </div>
      </div>
      <div className="stack">
        <div className="card filters" role="group" aria-label="Filter the audit log">
          <label>Person
            <select name="user_id" value={filters.user_id} onChange={change}>
              <option value="">Anyone</option>
              {users.map((u) => <option key={u.id} value={u.id}>{u.full_name}</option>)}
            </select>
          </label>
          <label>Action<input name="action" placeholder="e.g. document.created" value={filters.action} onChange={change} /></label>
          <label>Entity type<input name="entity_type" placeholder="e.g. document" value={filters.entity_type} onChange={change} /></label>
          <label>From<input name="date_from" type="date" value={filters.date_from} onChange={change} /></label>
          <label>To<input name="date_to" type="date" value={filters.date_to} onChange={change} /></label>
        </div>
        <FormError error={error} />
        <div className="card table-wrap">
          <AuditTable entries={data?.items ?? []} loading={!data && !error} />
        </div>
        {pages > 1 && (
          <nav className="pager" aria-label="Pages">
            <button className="small" disabled={page <= 1} onClick={() => setPage(page - 1)}>← Previous</button>
            <span className="muted">Page {page} of {pages}</span>
            <button className="small" disabled={page >= pages} onClick={() => setPage(page + 1)}>Next →</button>
          </nav>
        )}
      </div>
    </>
  );
}

/** The table itself; also used on a document's "Activity" section. */
export function AuditTable({ entries, loading }: { entries: AuditEntry[]; loading?: boolean }) {
  return (
    <table>
      <thead><tr><th>When</th><th>Who</th><th>Action</th><th>Details</th></tr></thead>
      <tbody>
        {entries.map((a) => (
          <tr key={a.id}>
            <td className="muted nowrap">{fmtDateTime(a.created_at)}</td>
            <td>{a.user_name ?? "System"}</td>
            <td className="mono">{a.action}</td>
            <td className="muted">{describeDetails(a.details) || "—"}</td>
          </tr>
        ))}
        {entries.length === 0 && <tr><td colSpan={4} className="empty">{loading ? "Loading…" : "No entries."}</td></tr>}
      </tbody>
    </table>
  );
}
