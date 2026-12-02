import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { AuthCard } from "../components/AuthCard";
import { FormError } from "../components/FormError";
import { useSubmit } from "../components/useSubmit";

export default function Login() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  const { onSubmit, busy, error } = useSubmit(async () => {
    await login(email, password);
    // Go back to the page they wanted before being sent to login (or the overview).
    navigate((location.state as { from?: string } | null)?.from ?? "/", { replace: true });
  });

  return (
    <AuthCard
      title="Welcome back"
      sub="Sign in to track your organization's documents."
      foot={<>New organization? <Link to="/signup">Start a free 14-day trial</Link></>}
    >
      <form noValidate onSubmit={onSubmit}>
        <label>
          Email
          <input type="email" autoComplete="email" required autoFocus value={email} onChange={(e) => setEmail(e.target.value)} />
        </label>
        <label>
          Password
          <input type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
        </label>
        <FormError error={error} />
        <button className="primary" type="submit" disabled={busy}>
          {busy ? "Signing in…" : "Sign in"}
        </button>
        <Link to="/forgot-password" className="muted" style={{ textAlign: "center" }}>
          Forgot your password?
        </Link>
      </form>
    </AuthCard>
  );
}
