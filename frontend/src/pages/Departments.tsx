import { useState } from "react";
import { api } from "../api/client";
import type { Department } from "../api/documents";
import { useAuth } from "../auth/AuthContext";
import { FormError } from "../components/FormError";
import { useLookups } from "../components/useLookups";
import { useSubmit } from "../components/useSubmit";
import { useToast } from "../components/Toast";
import { atLeast } from "../utils";

const EMPTY = { name: "", code: "", location: "", head_user_id: "" };

export default function Departments() {
  const { me } = useAuth();
  const toast = useToast();
  const { departments, users, userName, reload } = useLookups();
  const isAdmin = atLeast(me?.role, "admin");

  // editing: null = form closed, "new" = creating, otherwise the department being edited
  const [editing, setEditing] = useState<Department | "new" | null>(null);
  const [form, setForm] = useState(EMPTY);
  const [deleteError, setDeleteError] = useState<unknown>(null);

  const open = (d: Department | "new") => {
    setEditing(d);
    setForm(d === "new" ? EMPTY : { name: d.name, code: d.code ?? "", location: d.location ?? "", head_user_id: d.head_user_id ?? "" });
  };

  const { onSubmit, busy, error } = useSubmit(async () => {
    const body = {
      name: form.name.trim(),
      code: form.code.trim() || null,
      location: form.location.trim() || null,
      head_user_id: form.head_user_id || null,
    };
    if (editing === "new") await api("/departments", { method: "POST", body });
    else if (editing) await api(`/departments/${editing.id}`, { method: "PATCH", body });
    toast(editing === "new" ? "Department created" : "Department saved");
    setEditing(null);
    reload();
  });

  const remove = async (d: Department) => {
    if (!window.confirm(`Delete the department "${d.name}"?`)) return;
    setDeleteError(null);
    try {
      await api(`/departments/${d.id}`, { method: "DELETE" });
      toast("Department deleted");
      reload();
    } catch (e) {
      setDeleteError(e); // e.g. 409: it still holds active documents
    }
  };

  const change = (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setForm({ ...form, [e.target.name]: e.target.value });

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Departments</h1>
          <p>Where documents live and move between.</p>
        </div>
        {isAdmin && editing === null && <button className="primary" onClick={() => open("new")}>New department</button>}
      </div>

      <div className="stack">
        {editing !== null && (
          <div className="card">
            <h2>{editing === "new" ? "New department" : `Edit ${editing.name}`}</h2>
            <form noValidate onSubmit={onSubmit} style={{ marginTop: 14 }}>
              <div className="row">
                <label>Name<input name="name" required autoFocus value={form.name} onChange={change} placeholder="e.g. Registry" /></label>
                <label>Code <span className="hint">Optional short code</span><input name="code" maxLength={20} value={form.code} onChange={change} placeholder="REG" /></label>
              </div>
              <div className="row">
                <label>Location <span className="hint">Optional</span><input name="location" value={form.location} onChange={change} placeholder="Block A, Room 4" /></label>
                <label>
                  Head of department
                  <select name="head_user_id" value={form.head_user_id} onChange={change}>
                    <option value="">No head</option>
                    {users.filter((u) => u.is_active).map((u) => <option key={u.id} value={u.id}>{u.full_name}</option>)}
                  </select>
                </label>
              </div>
              <FormError error={error} />
              <div className="actions" style={{ justifyContent: "flex-start" }}>
                <button className="primary" type="submit" disabled={busy}>{editing === "new" ? "Create" : "Save"}</button>
                <button type="button" onClick={() => setEditing(null)}>Cancel</button>
              </div>
            </form>
          </div>
        )}

        <FormError error={deleteError} />

        <div className="card table-wrap">
          <table>
            <thead>
              <tr><th>Name</th><th>Code</th><th>Location</th><th>Head</th><th><span className="sr-only">Actions</span></th></tr>
            </thead>
            <tbody>
              {departments.map((d) => (
                <tr key={d.id}>
                  <td><strong>{d.name}</strong></td>
                  <td className="mono">{d.code ?? "—"}</td>
                  <td>{d.location ?? "—"}</td>
                  <td>{d.head_user_id ? userName(d.head_user_id) : "—"}</td>
                  <td>
                    {isAdmin && (
                      <div className="actions">
                        <button className="small" onClick={() => open(d)}>Edit</button>
                        <button className="small danger" onClick={() => remove(d)}>Delete</button>
                      </div>
                    )}
                  </td>
                </tr>
              ))}
              {departments.length === 0 && <tr><td colSpan={5} className="empty">No departments yet.</td></tr>}
            </tbody>
          </table>
        </div>
      </div>
    </>
  );
}
