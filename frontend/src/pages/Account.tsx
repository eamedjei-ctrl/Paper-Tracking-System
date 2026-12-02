import { useState } from "react";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { FormError } from "../components/FormError";
import { useToast } from "../components/Toast";
import { useSubmit } from "../components/useSubmit";
import { cap, fmtDateTime } from "../utils";

export default function Account() {
  const { me, reloadMe } = useAuth();
  const toast = useToast();
  const [fullName, setFullName] = useState(me?.full_name ?? "");
  const [phone, setPhone] = useState(me?.phone ?? "");

  const { onSubmit, busy, error } = useSubmit(async () => {
    await api(`/users/${me!.id}`, { method: "PATCH", body: { full_name: fullName, phone: phone || null } });
    await reloadMe();
    toast("Profile saved");
  });

  const sendReset = async () => {
    try {
      await api("/auth/forgot-password", { method: "POST", body: { email: me!.email }, auth: false });
      toast("Reset link sent (check the backend console)");
    } catch (e) {
      toast(e instanceof Error ? e.message : "Couldn't send the link");
    }
  };

  if (!me) return null;
  return (
    <>
      <div className="page-head">
        <div>
          <h1>My account</h1>
          <p>Your role is set by your organization's admins.</p>
        </div>
      </div>
      <div className="stack">
        <div className="card">
          <h2>Profile</h2>
          <form noValidate onSubmit={onSubmit} style={{ marginTop: 14 }}>
            <div className="row">
              <label>
                Full name
                <input required autoComplete="name" value={fullName} onChange={(e) => setFullName(e.target.value)} />
              </label>
              <label>
                Phone
                <input type="tel" autoComplete="tel" value={phone} onChange={(e) => setPhone(e.target.value)} />
              </label>
            </div>
            <dl className="kv" style={{ margin: 0 }}>
              <dt>Email</dt><dd>{me.email}</dd>
              <dt>Role</dt><dd>{cap(me.role)}</dd>
              <dt>Last sign-in</dt><dd>{fmtDateTime(me.last_login_at)}</dd>
            </dl>
            <FormError error={error} />
            <div><button className="primary" type="submit" disabled={busy}>Save</button></div>
          </form>
        </div>
        <div className="card">
          <h2>Password</h2>
          <p className="muted">To change your password, we'll send a reset link to {me.email}.</p>
          <button onClick={sendReset}>Send reset link</button>
        </div>
      </div>
    </>
  );
}
