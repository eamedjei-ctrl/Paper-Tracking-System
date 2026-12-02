import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ApiError, api } from "../api/client";
import type { Page, Role, User } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { Badge } from "../components/Badge";
import { FormError } from "../components/FormError";
import { RoleGate } from "../components/RoleGate";
import { useToast } from "../components/Toast";
import { ROLES, atLeast, cap, fmtDateTime } from "../utils";

export default function People() {
  const { me } = useAuth();
  const toast = useToast();
  const [data, setData] = useState<Page<User> | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [forbidden, setForbidden] = useState(false);

  const load = useCallback(async () => {
    try {
      setData(await api<Page<User>>("/users?size=100"));
    } catch (e) {
      // Staff and viewers may not list everyone: show just themselves instead.
      if (e instanceof ApiError && e.status === 403) setForbidden(true);
      else setError(e);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  if (!me) return null;
  const isAdmin = atLeast(me.role, "admin");

  // Run a change, show a toast, then reload the list.
  const act = async (fn: () => Promise<unknown>, ok: string) => {
    try {
      await fn();
      toast(ok);
    } catch (e) {
      toast(e instanceof Error ? e.message : "Something went wrong");
    }
    load();
  };

  const users = forbidden ? [me] : data?.items ?? [];
  const activeOwners = users.filter((u) => u.role === "owner" && u.is_active).length;

  return (
    <>
      <div className="page-head">
        <div>
          <h1>People</h1>
          <p>
            {forbidden
              ? "Only admins and owners can see everyone in the organization."
              : data
                ? `${data.total} ${data.total === 1 ? "person" : "people"} in ${me.organization.name}`
                : "Loading…"}
          </p>
        </div>
        <RoleGate min="admin">
          <Link to="/invitations" className="button primary">Invite someone</Link>
        </RoleGate>
      </div>

      <FormError error={error} />

      <div className="card table-wrap">
        <table>
          <thead>
            <tr>
              <th>Name</th>
              <th>Role</th>
              <th>Status</th>
              <th>Last sign-in</th>
              <th><span className="sr-only">Actions</span></th>
            </tr>
          </thead>
          <tbody>
            {users.map((u) => {
              const self = u.id === me.id;
              // Admins+ can edit others; never yourself; only owners touch owners; keep the last owner.
              const lastOwner = u.role === "owner" && activeOwners <= 1;
              const canEdit = isAdmin && !self && (u.role !== "owner" || me.role === "owner") && !lastOwner;
              const roleChoices = ROLES.filter((r) => r !== "owner" || me.role === "owner");
              return (
                <tr key={u.id}>
                  <td>
                    <strong>{u.full_name}</strong> {self && <Badge>You</Badge>}
                    <div className="muted">{u.email}</div>
                  </td>
                  <td>
                    {canEdit ? (
                      <select
                        aria-label={`Role for ${u.full_name}`}
                        value={u.role}
                        onChange={(e) => act(() => api(`/users/${u.id}`, { method: "PATCH", body: { role: e.target.value as Role } }), "Role updated")}
                      >
                        {roleChoices.map((r) => (
                          <option key={r} value={r}>{cap(r)}</option>
                        ))}
                      </select>
                    ) : (
                      <Badge color={u.role === "owner" ? "green" : ""}>{cap(u.role)}</Badge>
                    )}
                  </td>
                  <td>{u.is_active ? <Badge color="green">Active</Badge> : <Badge color="red">Deactivated</Badge>}</td>
                  <td className="muted">{fmtDateTime(u.last_login_at)}</td>
                  <td>
                    <div className="actions">
                      {canEdit &&
                        (u.is_active ? (
                          <button className="small danger" onClick={() => act(() => api(`/users/${u.id}`, { method: "DELETE" }), "Deactivated")}>
                            Deactivate
                          </button>
                        ) : (
                          <button className="small" onClick={() => act(() => api(`/users/${u.id}`, { method: "PATCH", body: { is_active: true } }), "Reactivated")}>
                            Reactivate
                          </button>
                        ))}
                    </div>
                  </td>
                </tr>
              );
            })}
            {users.length === 0 && data && (
              <tr><td colSpan={5} className="empty">No one here yet.</td></tr>
            )}
          </tbody>
        </table>
      </div>
      {isAdmin && <p className="muted" style={{ marginTop: 10 }}>You can't change your own role, and the last owner can't be demoted or deactivated.</p>}
    </>
  );
}
