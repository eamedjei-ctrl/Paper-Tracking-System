"use client";
import Link from "next/link";
import { use, useEffect, useMemo, useRef, useState } from "react";
import { ArrowLeft, ShieldAlert, ShieldCheck, Crown, LogOut, Mail, KeyRound, Download, StickyNote, Monitor, Check, Lock } from "lucide-react";
import { useAdmin } from "@/lib/admin";
import { WORKFLOW, STAGES } from "@/lib/workflow";
import { BlockDialog, StatusBadge, JourneyBar, EventRow, StepChip, AUDIT_LABEL } from "@/components/admin-ui";
import { Button, Card, Dialog, Field, inputCls, useToast } from "@/components/ui";
import { cn, download, formatBytes, relTime } from "@/lib/util";

const STATUS: Record<string, string> = { unread: "To read", in_progress: "In progress", read: "Read", revisit: "Revisit" };
const TABS = ["Timeline", "Journey", "Library", "Sessions", "Admin log"] as const;

export default function AdminUserPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const a = useAdmin();
  const toast = useToast();
  const u = a.users.find((x) => x.id === id);
  const [tab, setTab] = useState<(typeof TABS)[number]>("Timeline");
  const [blocking, setBlocking] = useState(false);
  const [notice, setNotice] = useState(false); const [msg, setMsg] = useState("");
  const [note, setNote] = useState("");
  const [stepFilter, setStepFilter] = useState("");
  const viewed = useRef(false);
  useEffect(() => { if (u && !viewed.current) { viewed.current = true; a.logView(u.id); } }, [u, a]);

  const events = useMemo(() => (a.overview?.events ?? []).filter((e) => e.userId === id), [a.overview, id]);
  const shown = stepFilter ? events.filter((e) => e.step === stepFilter) : events;
  const audit = useMemo(() => (a.overview?.audit ?? []).filter((x) => x.target_user_id === id), [a.overview, id]);
  const stepCounts = useMemo(() => { const m: Record<string, number> = {}; events.forEach((e) => (m[e.step] = (m[e.step] ?? 0) + 1)); return m; }, [events]);

  if (!u) return <div><Link href="/admin/users" className="text-sm text-accent">← Users</Link><p className="mt-6 text-ink-3">No account with id “{id}”.</p></div>;
  const next = WORKFLOW[u.reachedStep];
  const limit = u.paperLimit ?? (u.plan === "premium" ? null : 200);

  return (
    <div>
      <Link href="/admin/users" className="inline-flex items-center gap-1 text-sm text-ink-3 hover:text-ink"><ArrowLeft className="size-4" />All users</Link>

      {/* Header */}
      <div className="mt-4 flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
        <div className="flex items-center gap-4">
          <span className="relative flex size-14 shrink-0 items-center justify-center rounded-2xl bg-accent-soft text-lg font-semibold text-accent">
            {u.name.split(" ").map((p) => p[0]).join("").slice(0, 2)}
            {u.online && !u.blockedAt && <span className="absolute -right-0.5 -top-0.5 size-3.5 rounded-full border-2 border-paper bg-mint" title="Online now" />}
          </span>
          <div className="min-w-0">
            <h1 className="flex items-center gap-2 text-2xl font-semibold">{u.name}{u.isAdmin && <Crown className="size-4 text-amber" aria-label="Admin" />}</h1>
            <p className="text-sm text-ink-3">{u.email}</p>
            <div className="mt-1.5 flex flex-wrap items-center gap-2"><StatusBadge u={u} /><span className="rounded-full bg-stone px-2 py-0.5 text-xs font-medium capitalize text-ink-2">{u.plan}</span>{u.online && !u.blockedAt && <span className="text-xs font-medium text-mint">● Online now</span>}</div>
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button size="sm" onClick={() => setNotice(true)}><Mail className="size-3.5" />Send notice</Button>
          <Button size="sm" onClick={() => { a.resetPassword(u.id); toast("Password reset email sent (simulated)"); }}><KeyRound className="size-3.5" />Reset password</Button>
          <Button size="sm" disabled={!u.sessions.length} onClick={() => { a.forceSignOut(u.id); toast("All sessions ended"); }}><LogOut className="size-3.5" />Force sign-out</Button>
          <Button size="sm" onClick={() => { download(`${u.email}.json`, JSON.stringify({ account: u, activity: events }, null, 2), "application/json"); a.logExport(u.id); }}><Download className="size-3.5" />Export data</Button>
          {!(u.isAdmin && !u.blockedAt) && <Button size="sm" variant={u.blockedAt ? "primary" : "danger"} onClick={() => setBlocking(true)}>{u.blockedAt ? <><ShieldCheck className="size-3.5" />Unblock</> : <><ShieldAlert className="size-3.5" />Block</>}</Button>}
        </div>
      </div>
      {u.blockedAt && <p className="mt-4 rounded-xl bg-rose-soft p-3 text-sm text-rose">Blocked {relTime(u.blockedAt)}{u.blockedReason && ` — ${u.blockedReason}`}</p>}

      {/* Key numbers */}
      <div className="mt-6 grid grid-cols-2 gap-3 lg:grid-cols-5">
        {[["Workflow progress", `Step ${u.reachedStep} of 15`], ["Papers", limit ? `${u.papers} / ${limit}` : `${u.papers}`], ["Actions logged", events.length], ["PDF storage", formatBytes(u.storageBytes)], ["Last sign-in", u.lastSignInAt ? relTime(u.lastSignInAt) : "Never"]].map(([k, v]) => (
          <Card key={k as string} className="p-4"><p className="text-xs font-medium text-ink-3">{k}</p><p className="mt-1 text-lg font-semibold tabular-nums">{v}</p></Card>
        ))}
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-[1fr_320px]">
        <div className="min-w-0">
          <div role="tablist" className="mb-4 flex gap-1 overflow-x-auto border-b border-line">
            {TABS.map((t) => <button key={t} role="tab" aria-selected={tab === t} onClick={() => setTab(t)} className={cn("-mb-px whitespace-nowrap border-b-2 px-3 py-2 text-sm font-medium", tab === t ? "border-accent text-accent" : "border-transparent text-ink-3 hover:text-ink")}>{t}{t === "Timeline" && <span className="ml-1.5 text-xs text-ink-3">{events.length}</span>}</button>)}
          </div>

          {tab === "Timeline" && (
            <>
              <div className="mb-3 flex flex-wrap gap-1.5">
                <button onClick={() => setStepFilter("")} className={cn("rounded-full border px-2.5 py-1 text-xs font-medium", !stepFilter ? "border-accent bg-accent-soft text-accent" : "border-line text-ink-2")}>All steps</button>
                {WORKFLOW.filter((w) => stepCounts[w.id]).map((w) => <button key={w.id} onClick={() => setStepFilter(w.id)} className={cn("rounded-full border px-2.5 py-1 text-xs font-medium", stepFilter === w.id ? "border-accent bg-accent-soft text-accent" : "border-line text-ink-2")}>{w.n}. {w.label} · {stepCounts[w.id]}</button>)}
              </div>
              <Card className="divide-y divide-line">
                {shown.map((e) => <EventRow key={e.id} e={e} showUser={false} />)}
                {shown.length === 0 && <p className="px-4 py-10 text-center text-sm text-ink-3">No activity recorded.</p>}
              </Card>
            </>
          )}

          {tab === "Journey" && (
            <Card className="p-5">
              <p className="mb-4 text-sm text-ink-2">Where {u.name.split(" ")[0]} is in the user workflow. {next ? <>Next step: <strong>{next.n}. {next.label}</strong>.</> : "They've completed every step."}</p>
              <ol className="space-y-1">
                {WORKFLOW.map((w) => {
                  const done = w.n <= u.reachedStep; const st = STAGES[w.stage];
                  return (
                    <li key={w.id} className={cn("flex items-center gap-3 rounded-lg px-2 py-2", w.n === u.reachedStep + 1 && "bg-amber-soft/60")}>
                      <span className="flex size-6 shrink-0 items-center justify-center rounded-full text-[11px] font-bold" style={done ? { background: st.color, color: "#fff" } : { background: "var(--stone)", color: "var(--ink-3)" }}>{done ? <Check className="size-3.5" /> : w.n}</span>
                      <div className="min-w-0 flex-1"><p className={cn("text-sm font-medium", !done && "text-ink-3")}>{w.label}{w.premium && <span className="ml-1.5 text-[10px] font-semibold uppercase text-amber">Premium</span>}</p><p className="truncate text-xs text-ink-3">{w.desc}</p></div>
                      <span className="shrink-0 text-xs tabular-nums text-ink-3">{stepCounts[w.id] ? `${stepCounts[w.id]} actions` : done ? "" : w.n === u.reachedStep + 1 ? "Stuck here" : ""}</span>
                    </li>
                  );
                })}
              </ol>
            </Card>
          )}

          {tab === "Library" && (
            <Card className="overflow-hidden">
              <table className="w-full text-sm">
                <thead className="border-b border-line bg-stone/60 text-left text-xs uppercase tracking-wide text-ink-3"><tr><th className="px-4 py-2.5 font-medium">Paper</th><th className="px-3 py-2.5 font-medium">Status</th><th className="px-3 py-2.5 font-medium">Progress</th><th className="px-4 py-2.5 font-medium">Added</th></tr></thead>
                <tbody className="divide-y divide-line">
                  {u.library.map((p) => <tr key={p.id}><td className="px-4 py-2.5">{p.title}</td><td className="px-3 py-2.5 text-ink-2">{STATUS[p.status]}</td><td className="px-3 py-2.5"><div className="flex items-center gap-2"><div className="h-1.5 w-20 rounded-full bg-stone"><div className="h-full rounded-full bg-accent" style={{ width: `${p.progress}%` }} /></div><span className="text-xs tabular-nums text-ink-3">{p.progress}%</span></div></td><td className="px-4 py-2.5 text-ink-3">{relTime(p.addedAt)}</td></tr>)}
                  {u.library.length === 0 && <tr><td colSpan={4} className="px-4 py-10 text-center text-ink-3">No papers yet — they haven't reached step 6.</td></tr>}
                </tbody>
              </table>
              {u.collections.length > 0 && <div className="border-t border-line px-4 py-3 text-sm"><span className="text-ink-3">Collections: </span>{u.collections.join(" · ")}</div>}
              <p className="flex items-center gap-1.5 border-t border-line bg-stone/50 px-4 py-2 text-xs text-ink-3"><Lock className="size-3" />Titles and progress only. Note text and PDF contents stay private.</p>
            </Card>
          )}

          {tab === "Sessions" && (
            <Card className="divide-y divide-line">
              {u.sessions.map((s) => <div key={s.id} className="flex items-center gap-3 px-4 py-3 text-sm"><Monitor className="size-4 text-ink-3" /><div className="flex-1"><p className="font-medium">{s.device}{s.current && <span className="ml-2 text-xs font-normal text-mint">current</span>}</p><p className="text-xs text-ink-3">{s.location} · {s.ip}</p></div><span className="text-xs text-ink-3">{relTime(s.at)}</span></div>)}
              {u.sessions.length === 0 && <p className="px-4 py-10 text-center text-sm text-ink-3">No active sessions.</p>}
            </Card>
          )}

          {tab === "Admin log" && (
            <Card className="divide-y divide-line">
              {audit.map((x) => <div key={x.id} className="flex items-start justify-between gap-3 px-4 py-2.5 text-sm"><div><span className={cn("rounded-full px-2 py-0.5 text-xs font-medium", AUDIT_LABEL[x.action].tone)}>{AUDIT_LABEL[x.action].label}</span>{x.reason && <p className="mt-1 text-ink-2">{x.reason}</p>}<p className="mt-0.5 text-xs text-ink-3">by {x.admin_email}</p></div><span className="shrink-0 text-xs text-ink-3">{relTime(x.at)}</span></div>)}
              {audit.length === 0 && <p className="px-4 py-10 text-center text-sm text-ink-3">No admin actions on this account.</p>}
            </Card>
          )}
        </div>

        {/* Side panel: admin-only controls */}
        <div className="space-y-4">
          <Card className="p-5">
            <h2 className="text-sm font-semibold">Journey</h2>
            <div className="mt-3"><JourneyBar reached={u.reachedStep} /></div>
            {events[0] && <div className="mt-3 text-xs text-ink-3">Last action: <StepChip id={events[0].step} /> {relTime(events[0].at)}</div>}
          </Card>
          <Card className="p-5">
            <h2 className="text-sm font-semibold">Plan & limits</h2>
            <div className="mt-3 grid grid-cols-2 gap-1 rounded-lg bg-stone p-1">
              {(["standard", "premium"] as const).map((p) => <button key={p} onClick={() => { if (u.plan !== p) { a.setPlan(u.id, p); toast(`Plan changed to ${p}`); } }} className={cn("rounded-md py-1.5 text-sm font-medium capitalize", u.plan === p ? "bg-card shadow-[var(--shadow-card)]" : "text-ink-3")}>{p}</button>)}
            </div>
            <label className="mt-3 block text-xs text-ink-3" htmlFor="lim">Custom paper limit</label>
            <select id="lim" value={u.paperLimit ?? ""} onChange={(e) => { const v = e.target.value ? Number(e.target.value) : null; a.setLimit(u.id, v); toast("Limit updated"); }} className={cn(inputCls, "mt-1 h-9")}>
              <option value="">Plan default</option>{[100, 300, 500, 1000].map((n) => <option key={n} value={n}>{n} papers</option>)}
            </select>
            <p className="mt-2 text-xs text-ink-3">Subscription: {u.subStatus.replace("_", " ")}</p>
          </Card>
          <Card className="p-5">
            <h2 className="flex items-center gap-1.5 text-sm font-semibold"><StickyNote className="size-4" />Internal notes</h2>
            <form className="mt-3" onSubmit={(e) => { e.preventDefault(); if (!note.trim()) return; a.addNote(u.id, note.trim()); setNote(""); }}>
              <textarea value={note} onChange={(e) => setNote(e.target.value)} rows={2} placeholder="Only admins can see this" aria-label="Internal note" className={inputCls} />
              <Button size="sm" type="submit" className="mt-2 w-full" disabled={!note.trim()}>Add note</Button>
            </form>
            <ul className="mt-3 space-y-2">{u.adminNotes.map((n) => <li key={n.id} className="rounded-lg bg-stone p-2.5 text-sm">{n.text}<p className="mt-1 text-xs text-ink-3">{n.by} · {relTime(n.at)}</p></li>)}</ul>
          </Card>
          <Card className="p-5 text-sm">
            <dl className="space-y-2">{[["User ID", u.id], ["Research role", u.researchRole ?? "—"], ["Email confirmed", u.confirmed ? "Yes" : "No"], ["Joined", new Date(u.joinedAt).toLocaleDateString()]].map(([k, v]) => <div key={k} className="flex justify-between gap-2"><dt className="text-ink-3">{k}</dt><dd className="capitalize">{v}</dd></div>)}</dl>
          </Card>
        </div>
      </div>

      <BlockDialog user={blocking ? u : null} onClose={() => setBlocking(false)} />
      <Dialog open={notice} onClose={() => setNotice(false)} title={`Send a notice to ${u.name}`} description="Shown as a banner the next time they open PaperTrail (simulated in the demo).">
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); if (!msg.trim()) return; a.sendNotice(u.id, msg.trim()); toast("Notice sent"); setMsg(""); setNotice(false); }}>
          <Field label="Message" id="nmsg"><textarea id="nmsg" rows={3} maxLength={300} value={msg} onChange={(e) => setMsg(e.target.value)} className={inputCls} /></Field>
          <div className="flex justify-end gap-2"><Button type="button" variant="ghost" onClick={() => setNotice(false)}>Cancel</Button><Button type="submit" variant="primary" disabled={!msg.trim()}>Send</Button></div>
        </form>
      </Dialog>
    </div>
  );
}
