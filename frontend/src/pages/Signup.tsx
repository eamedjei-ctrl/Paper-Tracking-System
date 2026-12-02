import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { AuthCard } from "../components/AuthCard";
import { FormError } from "../components/FormError";
import { useSubmit } from "../components/useSubmit";

export default function Signup() {
  const { signup } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ organization_name: "", tracking_prefix: "", full_name: "", email: "", password: "" });

  // One change handler for every input: uses the input's "name" to know which field to update.
  const change = (e: React.ChangeEvent<HTMLInputElement>) => {
    let { value } = e.target;
    // The prefix may only contain capital letters and digits.
    if (e.target.name === "tracking_prefix") value = value.toUpperCase().replace(/[^A-Z0-9]/g, "");
    setForm({ ...form, [e.target.name]: value });
  };

  // Live preview of what their first document number will look like.
  const preview = `${form.tracking_prefix || "KNUST"}-${new Date().getFullYear()}-0001`;

  const { onSubmit, busy, error } = useSubmit(async () => {
    await signup(form);
    navigate("/", { replace: true });
  });

  return (
    <AuthCard
      title="Start your free trial"
      sub="14 days free. Set up your organization in a minute."
      foot={<>Already have an account? <Link to="/login">Sign in</Link></>}
    >
      <form noValidate onSubmit={onSubmit}>
        <label>
          Organization name
          <input name="organization_name" required placeholder="e.g. KNUST Registry" value={form.organization_name} onChange={change} autoFocus />
        </label>
        <label>
          Tracking prefix{" "}
          <span className="hint" id="prefix-hint">
            Letters and numbers. Your document numbers will look like <span className="mono" aria-live="polite">{preview}</span>
          </span>
          <input name="tracking_prefix" required placeholder="KNUST" maxLength={10} aria-describedby="prefix-hint" value={form.tracking_prefix} onChange={change} />
        </label>
        <div className="row">
          <label>
            Your full name
            <input name="full_name" autoComplete="name" required value={form.full_name} onChange={change} />
          </label>
          <label>
            Work email
            <input name="email" type="email" autoComplete="email" required value={form.email} onChange={change} />
          </label>
        </div>
        <label>
          Password <span className="hint">At least 8 characters</span>
          <input name="password" type="password" autoComplete="new-password" minLength={8} required value={form.password} onChange={change} />
        </label>
        <FormError error={error} />
        <button className="primary" type="submit" disabled={busy}>
          {busy ? "Creating…" : "Create organization"}
        </button>
      </form>
    </AuthCard>
  );
}
