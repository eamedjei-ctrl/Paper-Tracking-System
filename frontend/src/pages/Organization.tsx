import { useEffect, useState } from "react";
import { api } from "../api/client";
import type { Organization as Org } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { Badge } from "../components/Badge";
import { FormError } from "../components/FormError";
import { useToast } from "../components/Toast";
import { useSubmit } from "../components/useSubmit";
import { atLeast, fmtDate, trialInfo } from "../utils";

// The editable fields. (tracking_prefix is fixed forever, so it isn't here.)
const FIELDS = ["name", "email", "phone", "timezone", "logo_url"] as const;
type Field = (typeof FIELDS)[number];

export default function Organization() {
  const { me, setMe } = useAuth();
  const toast = useToast();
  const [org, setOrg] = useState<Org | null>(null);
  const [form, setForm] = useState<Record<Field, string>>({ name: "", email: "", phone: "", timezone: "", logo_url: "" });
  const [loadError, setLoadError] = useState<unknown>(null);
  const canEdit = atLeast(me?.role, "admin");

  const fill = (o: Org) => {
    setOrg(o);
    setForm({ name: o.name ?? "", email: o.email ?? "", phone: o.phone ?? "", timezone: o.timezone ?? "", logo_url: o.logo_url ?? "" });
  };

  useEffect(() => {
    api<Org>("/organization").then(fill).catch(setLoadError);
  }, []);

  const { onSubmit, busy, error } = useSubmit(async () => {
    // Empty boxes are sent as null ("no value").
    const body = Object.fromEntries(FIELDS.map((k) => [k, form[k].trim() || null]));
    const saved = await api<Org>("/organization", { method: "PATCH", body });
    fill(saved);
    if (me) setMe({ ...me, organization: saved }); // keep the sidebar name up to date
    toast("Saved");
  });

  const input = (name: Field, label: string, type = "text") => (
    <label>
      {label}
      <input name={name} type={type} value={form[name]} disabled={!canEdit} onChange={(e) => setForm({ ...form, [name]: e.target.value })} />
    </label>
  );

  if (loadError) return <FormError error={loadError} />;
  if (!org) return <div className="loading">Loading…</div>;
  const trial = trialInfo(org);

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Organization</h1>
          <p>{canEdit ? "Update your organization's details." : "Only admins and owners can change these details."}</p>
        </div>
      </div>
      <div className="stack">
        <div className="card">
          <h2>Account</h2>
          <dl className="kv">
            <dt>Tracking prefix</dt>
            <dd><span className="mono">{org.tracking_prefix}</span> <span className="muted">(fixed — every document number uses it)</span></dd>
            <dt>Web address name</dt>
            <dd className="mono">{org.slug}</dd>
            <dt>Plan</dt>
            <dd><Badge color={trial.color}>{trial.label}</Badge></dd>
            <dt>Created</dt>
            <dd>{fmtDate(org.created_at)}</dd>
          </dl>
        </div>
        <div className="card">
          <h2>Details</h2>
          <form noValidate onSubmit={onSubmit} style={{ marginTop: 14 }}>
            {input("name", "Name")}
            <div className="row">
              {input("email", "Contact email", "email")}
              {input("phone", "Phone", "tel")}
            </div>
            <div className="row">
              {input("timezone", "Timezone")}
              {input("logo_url", "Logo URL", "url")}
            </div>
            <FormError error={error} />
            {canEdit && (
              <div><button className="primary" type="submit" disabled={busy}>Save changes</button></div>
            )}
          </form>
        </div>
      </div>
    </>
  );
}
