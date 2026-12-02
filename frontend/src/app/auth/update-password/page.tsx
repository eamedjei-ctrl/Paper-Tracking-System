"use client";
import { Suspense, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { AuthShell, NOT_CONFIGURED } from "@/components/auth-shell";
import { Button, Field, inputCls } from "@/components/ui";
import { apiJson, setToken, isBackendConfigured } from "@/lib/api";

function Form() {
  const token = useSearchParams().get("token") ?? "";
  const [pw, setPw] = useState(""); const [err, setErr] = useState(""); const [busy, setBusy] = useState(false);
  if (!token) return <p className="text-sm">This page needs the link from your reset email. <Link href="/auth/reset" className="text-accent hover:underline">Request a new one</Link>.</p>;
  return (
    <form noValidate className="space-y-4" onSubmit={async (e) => {
      e.preventDefault(); setErr("");
      if (pw.length < 8) return setErr("Use at least 8 characters.");
      if (!isBackendConfigured) { setErr(NOT_CONFIGURED); return; }
      setBusy(true);
      try {
        const r = await apiJson<{ token: string }>("/api/auth/reset/confirm", { token, password: pw });
        setToken(r.token);
        window.location.href = "/app";
      } catch (e) { setBusy(false); setErr((e as Error).message); }
    }}>
      <Field label="New password" id="pw" error={err}><input id="pw" type="password" autoComplete="new-password" value={pw} onChange={(e) => setPw(e.target.value)} className={inputCls} /></Field>
      <Button variant="primary" type="submit" disabled={busy} className="w-full">{busy ? "Saving…" : "Save password"}</Button>
    </form>
  );
}

export default function UpdatePassword() {
  return <AuthShell title="Choose a new password"><Suspense><Form /></Suspense></AuthShell>;
}
