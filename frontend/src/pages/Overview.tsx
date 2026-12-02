import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { Invitation, Page, User } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { Badge } from "../components/Badge";
import { atLeast, fmtDate, trialInfo } from "../utils";

export default function Overview() {
  const { me } = useAuth();
  const [people, setPeople] = useState<number | null>(null);
  const [pending, setPending] = useState<number | null>(null);
  const [docs, setDocs] = useState<number | null>(null);
  const [overdue, setOverdue] = useState<number | null>(null);
  const isAdmin = atLeast(me?.role, "admin");

  useEffect(() => {
    // Staff and viewers aren't allowed to list users (403), so we just show "—" for them.
    api<Page<User>>("/users?size=1").then((d) => setPeople(d.total)).catch(() => setPeople(null));
    // We only need the "total" from the list endpoint, so ask for 1 item.
    api<Page<unknown>>("/documents?size=1").then((d) => setDocs(d.total)).catch(() => setDocs(null));
    api<Page<unknown>>("/documents?size=1&overdue=true").then((d) => setOverdue(d.total)).catch(() => setOverdue(null));
    if (isAdmin) {
      api<Page<Invitation>>("/invitations?size=100")
        .then((d) => setPending(d.items.filter((i) => i.status === "pending").length))
        .catch(() => setPending(null));
    }
  }, [isAdmin]);

  if (!me) return null;
  const org = me.organization;
  const trial = trialInfo(org);
  const hour = new Date().getHours();
  const greeting = hour < 12 ? "morning" : hour < 17 ? "afternoon" : "evening";

  return (
    <>
      <div className="page-head">
        <div>
          <h1>
            Good {greeting}, {me.full_name.split(" ")[0]}
          </h1>
          <p>
            {org.name} · document numbers start with <span className="mono">{org.tracking_prefix}-{new Date().getFullYear()}-</span>
          </p>
        </div>
      </div>

      <div className="grid">
        <div className="card stat">
          <div className="label">Plan</div>
          <div className="value" style={{ fontSize: 18, marginTop: 8 }}>
            <Badge color={trial.color}>{trial.label}</Badge>
          </div>
          <div className="muted" style={{ marginTop: 8 }}>{org.trial_ends_at ? `Ends ${fmtDate(org.trial_ends_at)}` : ""}</div>
        </div>
        <div className="card stat">
          <div className="label">People</div>
          <div className="value">{people ?? "—"}</div>
          <Link to="/users" className="muted">See everyone →</Link>
        </div>
        {isAdmin && (
          <div className="card stat">
            <div className="label">Pending invitations</div>
            <div className="value">{pending ?? "—"}</div>
            <Link to="/invitations" className="muted">Invite someone →</Link>
          </div>
        )}
        <div className="card stat">
          <div className="label">Documents tracked</div>
          <div className="value">{docs ?? "—"}</div>
          <Link to="/documents" className="muted">Open documents →</Link>
        </div>
        <div className="card stat">
          <div className="label">Overdue</div>
          <div className="value" style={overdue ? { color: "var(--danger)" } : undefined}>{overdue ?? "—"}</div>
          <Link to="/documents?overdue=true" className="muted">See overdue →</Link>
        </div>
      </div>

      <div className="card" style={{ marginTop: 16 }}>
        <h2>Getting started</h2>
        <ol className="steps">
          <li>
            Check your <Link to="/organization">organization details</Link>.
          </li>
          {isAdmin && (
            <li>
              <Link to="/invitations">Invite your colleagues</Link> as admins, staff or viewers.
            </li>
          )}
          {isAdmin && (
            <li>
              Add your <Link to="/departments">departments</Link> (Registry, Finance…).
            </li>
          )}
          <li>
            <Link to="/documents">Register your first document</Link> and write its tracking number on the paper.
          </li>
        </ol>
      </div>
    </>
  );
}
