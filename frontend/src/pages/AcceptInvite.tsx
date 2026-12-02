import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import type { Tokens } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { AuthCard } from "../components/AuthCard";
import { FormError } from "../components/FormError";
import { useSubmit } from "../components/useSubmit";

export default function AcceptInvite() {
  const [params] = useSearchParams();
  const token = params.get("token"); // from the link: /accept-invite?token=...
  const { startSession } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ full_name: "", phone: "", password: "" });
  const change = (e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, [e.target.name]: e.target.value });

  const { onSubmit, busy, error } = useSubmit(async () => {
    const tokens = await api<Tokens>("/invitations/accept", {
      method: "POST",
      body: { token, full_name: form.full_name, password: form.password, phone: form.phone || null },
      auth: false,
    });
    await startSession(tokens); // accepting signs you straight in
    navigate("/", { replace: true });
  });

  if (!token) {
    return (
      <AuthCard title="Invitation link missing">
        <p style={{ margin: 0 }}>Open the full link from your invitation.</p>
      </AuthCard>
    );
  }

  return (
    <AuthCard title="Join your team" sub="You've been invited to Paper Tracker. Set up your account.">
      <form noValidate onSubmit={onSubmit}>
        <label>
          Full name
          <input name="full_name" autoComplete="name" required autoFocus value={form.full_name} onChange={change} />
        </label>
        <label>
          Phone <span className="hint">Optional — for SMS alerts later</span>
          <input name="phone" type="tel" autoComplete="tel" value={form.phone} onChange={change} />
        </label>
        <label>
          Password <span className="hint">At least 8 characters</span>
          <input name="password" type="password" autoComplete="new-password" minLength={8} required value={form.password} onChange={change} />
        </label>
        <FormError error={error} />
        <button className="primary" type="submit" disabled={busy}>
          Accept invitation
        </button>
      </form>
    </AuthCard>
  );
}
