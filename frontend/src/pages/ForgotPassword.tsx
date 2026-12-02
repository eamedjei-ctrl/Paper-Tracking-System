import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { AuthCard } from "../components/AuthCard";
import { FormError } from "../components/FormError";
import { useSubmit } from "../components/useSubmit";

export default function ForgotPassword() {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);

  const { onSubmit, busy, error } = useSubmit(async () => {
    await api("/auth/forgot-password", { method: "POST", body: { email }, auth: false });
    setSent(true);
  });

  return (
    <AuthCard title="Reset your password" sub="We'll send a reset link to your email." foot={<Link to="/login">Back to sign in</Link>}>
      {sent ? (
        <div className="notice" role="status">
          If an account exists for <strong>{email}</strong>, a reset link is on its way.
          <br />
          <span className="muted">Email isn't connected yet: the link is printed in the backend's console log.</span>
        </div>
      ) : (
        <form noValidate onSubmit={onSubmit}>
          <label>
            Email
            <input type="email" autoComplete="email" required autoFocus value={email} onChange={(e) => setEmail(e.target.value)} />
          </label>
          <FormError error={error} />
          <button className="primary" type="submit" disabled={busy}>
            Send reset link
          </button>
        </form>
      )}
    </AuthCard>
  );
}
