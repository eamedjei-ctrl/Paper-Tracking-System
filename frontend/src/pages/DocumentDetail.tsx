import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ApiError, api } from "../api/client";
import { NEXT_STATUS, PRIORITIES, PRIORITY_COLOR, STATUS_COLOR, STATUS_LABEL, fmtDay, type Doc, type DocStatus, type Priority } from "../api/documents";
import { useAuth } from "../auth/AuthContext";
import { Badge } from "../components/Badge";
import { FormError } from "../components/FormError";
import { useLookups } from "../components/useLookups";
import { useSubmit } from "../components/useSubmit";
import { useToast } from "../components/Toast";
import { atLeast, cap, fmtDateTime } from "../utils";

export default function DocumentDetail() {
  const { id } = useParams();
  const { me } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const { deptName, userName } = useLookups();
  const [doc, setDoc] = useState<Doc | null>(null);
  const [loadError, setLoadError] = useState<unknown>(null);
  const [editing, setEditing] = useState(false);

  useEffect(() => {
    setDoc(null);
    setLoadError(null);
    api<Doc>(`/documents/${id}`).then(setDoc).catch(setLoadError);
  }, [id]);

  if (loadError) {
    const notFound = loadError instanceof ApiError && loadError.status === 404;
    return (
      <div className="card empty">
        {notFound ? "This document doesn't exist, or you don't have access to it." : <FormError error={loadError} />}
        <p><Link to="/documents">Back to documents</Link></p>
      </div>
    );
  }
  if (!doc || !me) return <div className="loading">Loading…</div>;

  const isAdmin = atLeast(me.role, "admin");
  // Same rule as the backend: creator, current holder, or admin+, and not archived.
  const canEdit = doc.status !== "archived" && me.role !== "viewer" && (isAdmin || doc.created_by === me.id || doc.current_holder_id === me.id);

  const remove = async () => {
    if (!window.confirm(`Delete ${doc.tracking_number}? It will be hidden from lists.`)) return;
    try {
      await api(`/documents/${doc.id}`, { method: "DELETE" });
      toast("Document deleted");
      navigate("/documents");
    } catch (e) {
      toast(e instanceof Error ? e.message : "Couldn't delete");
    }
  };

  return (
    <>
      <div className="page-head">
        <div>
          <p><Link to="/documents">← Documents</Link></p>
          <h1 className="mono tracking-big">{doc.tracking_number}</h1>
          <p style={{ color: "var(--ink)", fontSize: 16 }}>{doc.title}</p>
        </div>
        <div className="actions">
          {canEdit && !editing && <button onClick={() => setEditing(true)}>Edit</button>}
          {isAdmin && <button className="danger" onClick={remove}>Delete</button>}
        </div>
      </div>

      <div className="stack">
        {editing ? (
          <EditForm doc={doc} onSaved={(d) => { setDoc(d); setEditing(false); toast("Saved"); }} onCancel={() => setEditing(false)} />
        ) : (
          <div className="card">
            <div className="badges">
              <Badge color={STATUS_COLOR[doc.status]}>{STATUS_LABEL[doc.status]}</Badge>
              <Badge color={PRIORITY_COLOR[doc.priority]}>{cap(doc.priority)} priority</Badge>
              {doc.is_confidential && <Badge color="red">Confidential</Badge>}
              {doc.is_overdue && <Badge color="red">Overdue</Badge>}
            </div>
            <dl className="kv">
              <dt>Description</dt><dd style={{ whiteSpace: "pre-wrap" }}>{doc.description || "—"}</dd>
              <dt>Type</dt><dd>{doc.document_type || "—"}</dd>
              <dt>Due date</dt><dd>{fmtDay(doc.due_date)}</dd>
              <dt>Current holder</dt><dd>{userName(doc.current_holder_id)}</dd>
              <dt>Department</dt><dd>{deptName(doc.current_department_id)}</dd>
              <dt>Registered by</dt><dd>{userName(doc.created_by)}</dd>
              <dt>Registered</dt><dd>{fmtDateTime(doc.created_at)}</dd>
              <dt>Last updated</dt><dd>{fmtDateTime(doc.updated_at)}</dd>
            </dl>
          </div>
        )}

        {me.role !== "viewer" && <StatusCard doc={doc} onChanged={(d) => { setDoc(d); toast(`Status: ${STATUS_LABEL[d.status]}`); }} />}
      </div>
    </>
  );
}

// ---------------------------------------------------------------- change status
function StatusCard({ doc, onChanged }: { doc: Doc; onChanged: (d: Doc) => void }) {
  const choices = NEXT_STATUS[doc.status]; // only the moves the backend allows
  const [next, setNext] = useState<DocStatus | "">(choices[0] ?? "");
  const [remarks, setRemarks] = useState("");

  useEffect(() => setNext(NEXT_STATUS[doc.status][0] ?? ""), [doc.status]);

  const { onSubmit, busy, error } = useSubmit(async () => {
    const d = await api<Doc>(`/documents/${doc.id}/status`, { method: "PATCH", body: { status: next, remarks: remarks.trim() || null } });
    setRemarks("");
    onChanged(d);
  });

  return (
    <div className="card">
      <h2>Status</h2>
      {choices.length === 0 ? (
        <p className="muted">This document is {STATUS_LABEL[doc.status].toLowerCase()}. Its status can't change any more.</p>
      ) : (
        <form noValidate onSubmit={onSubmit} style={{ marginTop: 14 }}>
          <fieldset className="choices">
            <legend className="sr-only">Move to</legend>
            {choices.map((s) => (
              <label key={s} className="check">
                <input type="radio" name="next" value={s} checked={next === s} onChange={() => setNext(s)} />
                {STATUS_LABEL[s]}
              </label>
            ))}
          </fieldset>
          <label>Remarks <span className="hint">Optional — why are you changing it?</span>
            <textarea rows={2} value={remarks} onChange={(e) => setRemarks(e.target.value)} />
          </label>
          <FormError error={error} />
          <div><button className="primary" type="submit" disabled={busy || !next}>Move to {next ? STATUS_LABEL[next] : "…"}</button></div>
        </form>
      )}
    </div>
  );
}

// ---------------------------------------------------------------- edit details
function EditForm({ doc, onSaved, onCancel }: { doc: Doc; onSaved: (d: Doc) => void; onCancel: () => void }) {
  const [form, setForm] = useState({
    title: doc.title,
    description: doc.description ?? "",
    document_type: doc.document_type ?? "",
    priority: doc.priority as Priority,
    due_date: doc.due_date ?? "",
  });
  const change = (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setForm({ ...form, [e.target.name]: e.target.value });

  const { onSubmit, busy, error } = useSubmit(async () => {
    onSaved(await api<Doc>(`/documents/${doc.id}`, {
      method: "PATCH",
      body: {
        title: form.title.trim(),
        description: form.description.trim() || null,
        document_type: form.document_type.trim() || null,
        priority: form.priority,
        due_date: form.due_date || null,
      },
    }));
  });

  return (
    <div className="card">
      <h2>Edit details</h2>
      <form noValidate onSubmit={onSubmit} style={{ marginTop: 14 }}>
        <label>Title<input name="title" required autoFocus value={form.title} onChange={change} /></label>
        <label>Description<textarea name="description" rows={3} value={form.description} onChange={change} /></label>
        <div className="row">
          <label>Type<input name="document_type" value={form.document_type} onChange={change} /></label>
          <label>Priority
            <select name="priority" value={form.priority} onChange={change}>
              {PRIORITIES.map((p) => <option key={p} value={p}>{cap(p)}</option>)}
            </select>
          </label>
        </div>
        <label>Due date<input name="due_date" type="date" value={form.due_date} onChange={change} /></label>
        <FormError error={error} />
        <div className="actions" style={{ justifyContent: "flex-start" }}>
          <button className="primary" type="submit" disabled={busy}>Save</button>
          <button type="button" onClick={onCancel}>Cancel</button>
        </div>
      </form>
    </div>
  );
}
