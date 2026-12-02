import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import { PRIORITIES, PRIORITY_COLOR, STATUSES, STATUS_COLOR, STATUS_LABEL, fmtDay, type Doc, type Priority } from "../api/documents";
import type { Page } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { Badge } from "../components/Badge";
import { FormError } from "../components/FormError";
import { useLookups } from "../components/useLookups";
import { useSubmit } from "../components/useSubmit";
import { atLeast, cap } from "../utils";

const PAGE_SIZE = 20;
const SORTS = [
  { value: "-created_at", label: "Newest first" },
  { value: "created_at", label: "Oldest first" },
  { value: "due_date", label: "Due soonest" },
  { value: "-priority", label: "Most urgent" },
];

export default function Documents() {
  const { me } = useAuth();
  const { departments, deptName, userName } = useLookups();
  const canCreate = atLeast(me?.role, "staff"); // viewers are read-only

  // Filters live in the URL (?q=...&status=...) so the browser Back button and links keep them.
  const [params, setParams] = useSearchParams();
  const q = params.get("q") ?? "";
  const status = params.get("status") ?? "";
  const priority = params.get("priority") ?? "";
  const department = params.get("department_id") ?? "";
  const overdue = params.get("overdue") === "true";
  const sort = params.get("sort") ?? "-created_at";
  const page = Number(params.get("page") ?? "1");

  const setParam = (key: string, value: string) => {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    if (key !== "page") next.delete("page"); // changing a filter goes back to page 1
    setParams(next, { replace: true });
  };

  const [search, setSearch] = useState(q);
  const [data, setData] = useState<Page<Doc> | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [showNew, setShowNew] = useState(false);
  const [created, setCreated] = useState<Doc | null>(null);

  const load = () => {
    const query = new URLSearchParams({ sort, page: String(page), size: String(PAGE_SIZE) });
    if (q) query.set("q", q);
    if (status) query.set("status", status);
    if (priority) query.set("priority", priority);
    if (department) query.set("department_id", department);
    if (overdue) query.set("overdue", "true");
    setError(null);
    api<Page<Doc>>(`/documents?${query}`).then(setData).catch(setError);
  };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(load, [q, status, priority, department, overdue, sort, page]);

  // Wait until the user stops typing for a moment before searching.
  useEffect(() => {
    const t = setTimeout(() => search !== q && setParam("q", search.trim()), 350);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [search]);

  const pages = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 1;

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Documents</h1>
          <p>{data ? `${data.total} document${data.total === 1 ? "" : "s"}` : "Loading…"}</p>
        </div>
        {canCreate && !showNew && <button className="primary" onClick={() => { setShowNew(true); setCreated(null); }}>New document</button>}
      </div>

      <div className="stack">
        {created && (
          <div className="notice" role="status">
            Registered <strong>{created.title}</strong>. Its tracking number is{" "}
            <Link to={`/documents/${created.id}`} className="mono tracking-big">{created.tracking_number}</Link>
            {" "}— write it on the paper copy.
          </div>
        )}

        {showNew && (
          <NewDocumentForm
            departments={departments}
            onCancel={() => setShowNew(false)}
            onCreated={(doc) => { setCreated(doc); setShowNew(false); load(); }}
          />
        )}

        <div className="card filters" role="group" aria-label="Filter documents">
          <label>Search<input type="search" placeholder="Title, number or description" value={search} onChange={(e) => setSearch(e.target.value)} /></label>
          <label>Status
            <select value={status} onChange={(e) => setParam("status", e.target.value)}>
              <option value="">Any</option>
              {STATUSES.map((s) => <option key={s} value={s}>{STATUS_LABEL[s]}</option>)}
            </select>
          </label>
          <label>Priority
            <select value={priority} onChange={(e) => setParam("priority", e.target.value)}>
              <option value="">Any</option>
              {PRIORITIES.map((p) => <option key={p} value={p}>{cap(p)}</option>)}
            </select>
          </label>
          <label>Department
            <select value={department} onChange={(e) => setParam("department_id", e.target.value)}>
              <option value="">Any</option>
              {departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
            </select>
          </label>
          <label>Sort
            <select value={sort} onChange={(e) => setParam("sort", e.target.value)}>
              {SORTS.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
            </select>
          </label>
          <label className="check">
            <input type="checkbox" checked={overdue} onChange={(e) => setParam("overdue", e.target.checked ? "true" : "")} />
            Overdue only
          </label>
        </div>

        <FormError error={error} />

        <div className="card table-wrap">
          <table>
            <thead>
              <tr><th>Number</th><th>Title</th><th>Status</th><th>Priority</th><th>Holder</th><th>Department</th><th>Due</th></tr>
            </thead>
            <tbody>
              {data?.items.map((d) => (
                <tr key={d.id}>
                  <td className="mono nowrap"><Link to={`/documents/${d.id}`}>{d.tracking_number}</Link></td>
                  <td>{d.title} {d.is_confidential && <Badge color="red">Confidential</Badge>}</td>
                  <td><Badge color={STATUS_COLOR[d.status]}>{STATUS_LABEL[d.status]}</Badge></td>
                  <td><Badge color={PRIORITY_COLOR[d.priority]}>{cap(d.priority)}</Badge></td>
                  <td>{userName(d.current_holder_id)}</td>
                  <td>{deptName(d.current_department_id)}</td>
                  <td className="nowrap">{fmtDay(d.due_date)} {d.is_overdue && <Badge color="red">Overdue</Badge>}</td>
                </tr>
              ))}
              {data && data.items.length === 0 && <tr><td colSpan={7} className="empty">No documents match.</td></tr>}
            </tbody>
          </table>
        </div>

        {pages > 1 && (
          <nav className="pager" aria-label="Pages">
            <button className="small" disabled={page <= 1} onClick={() => setParam("page", String(page - 1))}>← Previous</button>
            <span className="muted">Page {page} of {pages}</span>
            <button className="small" disabled={page >= pages} onClick={() => setParam("page", String(page + 1))}>Next →</button>
          </nav>
        )}
      </div>
    </>
  );
}

// ---------------------------------------------------------------- the "New document" form
function NewDocumentForm({ departments, onCreated, onCancel }: {
  departments: { id: string; name: string }[];
  onCreated: (doc: Doc) => void;
  onCancel: () => void;
}) {
  const [form, setForm] = useState({ title: "", description: "", document_type: "", priority: "normal" as Priority, due_date: "", department_id: "", is_confidential: false });
  const change = (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setForm({ ...form, [e.target.name]: e.target.value });

  const { onSubmit, busy, error } = useSubmit(async () => {
    const doc = await api<Doc>("/documents", {
      method: "POST",
      body: {
        title: form.title.trim(),
        description: form.description.trim() || null,
        document_type: form.document_type.trim() || null,
        priority: form.priority,
        is_confidential: form.is_confidential,
        due_date: form.due_date || null,
        department_id: form.department_id || null,
      },
    });
    onCreated(doc);
  });

  return (
    <div className="card">
      <h2>New document</h2>
      <form noValidate onSubmit={onSubmit} style={{ marginTop: 14 }}>
        <label>Title<input name="title" required autoFocus value={form.title} onChange={change} placeholder="e.g. Admission letter – Kofi Mensah" /></label>
        <label>Description <span className="hint">Optional</span><textarea name="description" rows={3} value={form.description} onChange={change} /></label>
        <div className="row">
          <label>Type <span className="hint">Optional, e.g. Letter, Memo</span><input name="document_type" value={form.document_type} onChange={change} /></label>
          <label>Priority
            <select name="priority" value={form.priority} onChange={change}>
              {PRIORITIES.map((p) => <option key={p} value={p}>{cap(p)}</option>)}
            </select>
          </label>
        </div>
        <div className="row">
          <label>Due date <span className="hint">Optional</span><input name="due_date" type="date" value={form.due_date} onChange={change} /></label>
          <label>Department <span className="hint">Optional</span>
            <select name="department_id" value={form.department_id} onChange={change}>
              <option value="">None</option>
              {departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
            </select>
          </label>
        </div>
        <label className="check">
          <input type="checkbox" checked={form.is_confidential} onChange={(e) => setForm({ ...form, is_confidential: e.target.checked })} />
          Confidential — only the holder, creator, department head and admins can see it
        </label>
        <FormError error={error} />
        <div className="actions" style={{ justifyContent: "flex-start" }}>
          <button className="primary" type="submit" disabled={busy}>Register document</button>
          <button type="button" onClick={onCancel}>Cancel</button>
        </div>
      </form>
    </div>
  );
}
