"use client";
import { useEffect, useState } from "react";
import { ShieldAlert, ShieldCheck } from "lucide-react";
import { Button, Dialog, Field, inputCls, useToast } from "./ui";
import Link from "next/link";
import { useAdmin, type AdminUser, type AdminEvent, type AuditAction } from "@/lib/admin";
import { WORKFLOW, STAGES } from "@/lib/workflow";
import { relTime } from "@/lib/util";
import { cn } from "@/lib/util";

export function Stat({ label, value, hint, tone }: { label: string; value: React.ReactNode; hint?: string; tone?: "rose" | "mint" | "amber" }) {
  return (
    <div className="rounded-[var(--radius-card)] border border-line bg-card p-4 shadow-[var(--shadow-card)]">
      <p className="text-xs font-medium uppercase tracking-wide text-ink-3">{label}</p>
      <p className={cn("mt-2 text-3xl font-semibold tabular-nums", tone === "rose" && "text-rose", tone === "mint" && "text-mint", tone === "amber" && "text-amber")}>{value}</p>
      {hint && <p className="mt-0.5 text-xs text-ink-3">{hint}</p>}
    </div>
  );
}

export function StatusBadge({ u }: { u: AdminUser }) {
  if (u.blockedAt) return <span className="inline-flex items-center gap-1 rounded-full bg-rose-soft px-2 py-0.5 text-xs font-medium text-rose"><ShieldAlert className="size-3" aria-hidden />Blocked</span>;
  if (!u.confirmed) return <span className="rounded-full bg-amber-soft px-2 py-0.5 text-xs font-medium text-amber">Unconfirmed</span>;
  return <span className="inline-flex items-center gap-1 rounded-full bg-mint-soft px-2 py-0.5 text-xs font-medium text-mint"><ShieldCheck className="size-3" aria-hidden />Active</span>;
}

const REASONS = ["Spam or abusive content", "Suspicious sign-in activity", "Payment fraud / chargeback", "Terms of service violation", "Requested by the account owner"];

export function BlockDialog({ user, onClose }: { user: AdminUser | null; onClose: () => void }) {
  const { setBlocked } = useAdmin();
  const toast = useToast();
  const [reason, setReason] = useState(""); const [custom, setCustom] = useState(""); const [err, setErr] = useState(""); const [busy, setBusy] = useState(false);
  useEffect(() => { if (user) { setReason(""); setCustom(""); setErr(""); } }, [user]);
  if (!user) return null;
  const unblocking = !!user.blockedAt;
  const finalReason = reason === "other" ? custom.trim() : reason;
  return (
    <Dialog open={!!user} onClose={onClose} title={unblocking ? `Unblock ${user.name || user.email}?` : `Block ${user.name || user.email}?`}
      description={unblocking ? "They'll be able to sign in and use PaperTrail again." : "They'll be signed out, can't sign in, and every API request from them is refused. Their data is kept, not deleted."}>
      <form className="space-y-4" onSubmit={async (e) => {
        e.preventDefault(); setErr("");
        if (!unblocking && !finalReason) return setErr("Choose or write a reason. It's saved in the audit log.");
        setBusy(true);
        try { await setBlocked(user.id, !unblocking, finalReason || undefined); toast(unblocking ? "Account unblocked" : "Account blocked"); onClose(); }
        catch (e2) { setErr(e2 instanceof Error ? e2.message : "Couldn't update"); } finally { setBusy(false); }
      }}>
        <div className="rounded-xl bg-stone p-3 text-sm"><p className="font-medium">{user.email}</p><p className="text-xs text-ink-3">{user.papers} papers · {user.plan} plan{user.isAdmin && " · admin"}</p>
          {unblocking && user.blockedReason && <p className="mt-1 text-xs text-rose">Blocked for: {user.blockedReason}</p>}</div>
        {!unblocking && <>
          <fieldset><legend className="mb-1.5 text-[13px] font-medium">Reason</legend>
            <div className="space-y-1">{[...REASONS, "other"].map((r) => (
              <label key={r} className="flex cursor-pointer items-center gap-2 rounded-lg px-2 py-1.5 text-sm hover:bg-stone"><input type="radio" name="reason" value={r} checked={reason === r} onChange={() => setReason(r)} className="accent-[var(--rose)]" />{r === "other" ? "Other…" : r}</label>
            ))}</div>
          </fieldset>
          {reason === "other" && <Field label="Describe the reason" id="breason"><textarea id="breason" rows={2} maxLength={500} value={custom} onChange={(e) => setCustom(e.target.value)} className={inputCls} /></Field>}
        </>}
        {err && <p role="alert" className="text-sm text-rose">{err}</p>}
        <div className="flex justify-end gap-2"><Button type="button" variant="ghost" onClick={onClose}>Cancel</Button>
          <Button type="submit" variant={unblocking ? "primary" : "danger"} disabled={busy}>{busy ? "Saving…" : unblocking ? "Unblock account" : "Block account"}</Button></div>
      </form>
    </Dialog>
  );
}

export const KIND_LABEL: Record<string, string> = { visit: "Visited a page", signin: "Signed in", onboarding: "Completed onboarding", added: "Added a paper", doi: "Looked up a DOI", import: "Imported references", duplicate: "Skipped a duplicate", search: "Searched the library", status: "Changed reading status", upload: "Uploaded a PDF", note: "Edited notes", view: "Saved a view", collection: "Updated a collection", reminder: "Set a reminder", comment: "Commented on a shared paper", export: "Exported citations" };

export const AUDIT_LABEL: Record<AuditAction, { label: string; tone: string }> = {
  block: { label: "Blocked", tone: "bg-rose-soft text-rose" }, unblock: { label: "Unblocked", tone: "bg-mint-soft text-mint" },
  view_user: { label: "Viewed account", tone: "bg-stone text-ink-2" }, change_plan: { label: "Changed plan", tone: "bg-accent-soft text-accent" },
  force_signout: { label: "Forced sign-out", tone: "bg-amber-soft text-amber" }, send_notice: { label: "Sent notice", tone: "bg-accent-soft text-accent" },
  reset_password: { label: "Password reset", tone: "bg-amber-soft text-amber" }, export_user: { label: "Exported data", tone: "bg-stone text-ink-2" },
  admin_note: { label: "Internal note", tone: "bg-stone text-ink-2" }, set_limit: { label: "Changed limit", tone: "bg-accent-soft text-accent" },
};

/** Small "Step 6 · Add papers" chip, coloured by workflow stage. */
export function StepChip({ id }: { id: string }) {
  const s = WORKFLOW.find((w) => w.id === id);
  if (!s) return null;
  const st = STAGES[s.stage];
  return <span className="inline-flex shrink-0 items-center gap-1 rounded-md px-1.5 py-0.5 text-[11px] font-medium" style={{ background: st.soft, color: st.color }}><span className="font-mono">{s.n}</span>{s.label}</span>;
}

/** 15 segments showing how far an account has got through the user workflow. */
export function JourneyBar({ reached, compact }: { reached: number; compact?: boolean }) {
  return (
    <div className="flex items-center gap-2" role="img" aria-label={`Reached step ${reached} of ${WORKFLOW.length}`}>
      <div className={cn("flex gap-0.5", compact ? "w-24" : "w-full")}>
        {WORKFLOW.map((w) => <span key={w.id} title={`${w.n}. ${w.label}`} className="h-1.5 flex-1 rounded-full" style={{ background: w.n <= reached ? STAGES[w.stage].color : "var(--line)" }} />)}
      </div>
      <span className="shrink-0 text-xs tabular-nums text-ink-3">{reached}/{WORKFLOW.length}</span>
    </div>
  );
}

export function EventRow({ e, showUser = true }: { e: AdminEvent; showUser?: boolean }) {
  return (
    <div className={cn("flex items-start gap-3 px-4 py-2.5 text-sm", e.live && "animate-[flash_1.6s_ease-out]")}>
      <div className="min-w-0 flex-1">
        <p className="truncate">{e.detail}</p>
        <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-ink-3">
          <StepChip id={e.step} />
          {showUser && <Link href={`/admin/users/${e.userId}`} className="truncate hover:text-accent hover:underline">{e.user}</Link>}
          <span>{e.device}</span>
        </div>
      </div>
      <time className="shrink-0 text-xs text-ink-3" dateTime={e.at} title={new Date(e.at).toLocaleString()}>{relTime(e.at)}</time>
    </div>
  );
}
