import { useCallback, useEffect, useState } from "react";
import { api } from "../api/client";
import type { Invitation, InvitationStatus, Page, Role } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { Badge } from "../components/Badge";
import { FormError } from "../components/FormError";
import { useToast } from "../components/Toast";
import { useSubmit } from "../components/useSubmit";
import { ROLES, cap, fmtDate, type BadgeColor } from "../utils";

const STATUS_COLOR: Record<InvitationStatus, BadgeColor> = { pending: "amber", accepted: "green", revoked: "red", expired: "" };

export default function Invitations() {
  const { me } = useAuth();
  const toast = useToast();
  const [data, setData] = useState<Page<Invitation> | null>(null);
  const [loadError, setLoadError] = useState<unknown>(null);
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<Role>("staff");
  const [created, setCreated] = useState<Invitation | null>(null); // the invite we just made

  const load = useCallback(() => {
    api<Page<Invitation>>("/invitations?size=100").then(setData).catch(setLoadError);
  }, []);
  useEffect(load, [load]);

  const { onSubmit, busy, error } = useSubmit(async () => {
    const inv = await api<Invitation>("/invitations", { method: "POST", body: { email, role } });
    setEmail("");
    load();
    if (inv.invite_url) setCreated(inv);
    else toast("Invitation sent");
  });

  const revoke = async (id: string) => {
    try {
      await api(`/invitations/${id}`, { method: "DELETE" });
      toast("Invitation revoked");
    } catch (e) {
      toast(e instanceof Error ? e.message : "Couldn't revoke");
    }
    load();
  };

  const copy = (url: string) =>
    navigator.clipboard.writeText(url).then(
      () => toast("Link copied"),
      () => toast("Couldn't copy — select the link and copy it yourself"),
    );

  if (!me) return null;
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Invitations</h1>
          <p>Invite colleagues to {me.organization.name}. Links stay valid for 7 days.</p>
        </div>
      </div>

      <div className="stack">
        <div className="card">
          <h2>Invite someone</h2>
          <form noValidate onSubmit={onSubmit} style={{ marginTop: 14 }}>
            <div className="row">
              <label>
                Email
                <input type="email" required placeholder="colleague@example.com" value={email} onChange={(e) => setEmail(e.target.value)} />
              </label>
              <label>
                Role
                <select value={role} onChange={(e) => setRole(e.target.value as Role)}>
                  {ROLES.filter((r) => r !== "owner" || me.role === "owner").map((r) => (
                    <option key={r} value={r}>{cap(r)}</option>
                  ))}
                </select>
              </label>
            </div>
            <p className="muted" style={{ margin: 0 }}>
              <strong>Admin</strong>: manages people and sees everything · <strong>Staff</strong>: creates and passes on documents · <strong>Viewer</strong>: read-only
            </p>
            <FormError error={error} />
            <div>
              <button className="primary" type="submit" disabled={busy}>Send invitation</button>
            </div>
          </form>

          {created?.invite_url && (
            <div className="notice" style={{ marginTop: 14 }} role="status">
              Invitation created for <strong>{created.email}</strong>. Email isn't connected yet, so send them this link yourself:
              <div className="link-box">
                <input readOnly value={created.invite_url} aria-label="Invitation link" onFocus={(e) => e.target.select()} />
                <button className="small" type="button" onClick={() => copy(created.invite_url!)}>Copy</button>
              </div>
            </div>
          )}
        </div>

        <FormError error={loadError} />
        <div className="card table-wrap">
          <table>
            <thead>
              <tr><th>Email</th><th>Role</th><th>Status</th><th>When</th><th><span className="sr-only">Actions</span></th></tr>
            </thead>
            <tbody>
              {data?.items.map((i) => (
                <tr key={i.id}>
                  <td><strong>{i.email}</strong></td>
                  <td>{cap(i.role)}</td>
                  <td><Badge color={STATUS_COLOR[i.status] ?? ""}>{cap(i.status)}</Badge></td>
                  <td className="muted">
                    {i.status === "pending" ? `Expires ${fmtDate(i.expires_at)}` : i.accepted_at ? `Joined ${fmtDate(i.accepted_at)}` : fmtDate(i.created_at)}
                  </td>
                  <td>
                    <div className="actions">
                      {i.status === "pending" && <button className="small danger" onClick={() => revoke(i.id)}>Revoke</button>}
                    </div>
                  </td>
                </tr>
              ))}
              {data && data.items.length === 0 && <tr><td colSpan={5} className="empty">No invitations yet.</td></tr>}
              {!data && !loadError && <tr><td colSpan={5} className="empty">Loading invitations…</td></tr>}
            </tbody>
          </table>
        </div>
      </div>
    </>
  );
}
