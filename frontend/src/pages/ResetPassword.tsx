import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import { AuthCard } from "../components/AuthCard";
import { FormError } from "../components/FormError";
import { useSubmit } from "../components/useSubmit";

export default function ResetPassword() {
  const [params] = useSearchParams();
  const token = params.get("token"); // from the link: /reset-password?token=...
  const [password, setPassword] = useState("");
  const [done, setDone] = useState(false);

  const { onSubmit, busy, error } = useSubmit(async () => {
    await api("/auth/reset-password", { method: "POST", body: { token, new_password: password }, auth: false });
    setDone(true);
  });

  if (!token) {
    return (
      <AuthCard title="Link missing" foot={<Link to="/forgot-password">Request a new link</Link>}>
        <p style={{ margin: 0 }}>Open the full link from your reset email.</p>
      </AuthCard>
    );
  }

  return (
    <AuthCard title="Choose a new password">
      {done ? (
        <div className="notice" role="status">
          Password changed. <Link to="/login">Sign in</Link> with your new password.
        </div>
      ) : (
        <form noValidate onSubmit={onSubmit}>
          <label>
            New password <span className="hint">At least 8 characters</span>
            <input type="password" autoComplete="new-password" minLength={8} required autoFocus value={password} onChange={(e) => setPassword(e.target.value)} />
          </label>
          <FormError error={error} />
          <button className="primary" type="submit" disabled={busy}>
            Save password
          </button>
        </form>
      )}
    </AuthCard>
  );
}
