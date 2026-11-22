"use client";
import Link from "next/link";
import { useMemo, useState } from "react";
import { Eye, Radio, Route, ShieldCheck, Crown, LogOut, Download, ScrollText, Users } from "lucide-react";
import { useAdmin } from "@/lib/admin";
import { WORKFLOW, STAGES } from "@/lib/workflow";
import { JourneyBar } from "@/components/admin-ui";
import { Card } from "@/components/ui";
import { cn } from "@/lib/util";

/** What an admin can do that a normal user can't — mapped against the user workflow. */
const POWERS = [
  { icon: Radio, t: "See every account live", b: "A real-time feed of every action, tagged with the workflow step it belongs to.", href: "/admin/activity" },
  { icon: Route, t: "Follow each user's journey", b: "See which of the 15 steps each person has reached and where they're stuck.", href: "/admin/workflow" },
  { icon: Eye, t: "Inspect any account", b: "Timeline, library (titles and progress), collections, devices and sessions.", href: "/admin/users" },
  { icon: Crown, t: "Change plans and limits", b: "Upgrade or downgrade any account and set custom paper limits. Users can only pay to upgrade themselves.", href: "/admin/users" },
  { icon: ShieldCheck, t: "Block, unblock and reset", b: "Block abusive accounts, send password resets and post notices to a user.", href: "/admin/users" },
  { icon: LogOut, t: "End sessions", b: "Sign a user out on every device at once.", href: "/admin/users" },
  { icon: Download, t: "Export any account", b: "Download one person's account and activity as JSON, for support or data requests.", href: "/admin/users" },
  { icon: ScrollText, t: "Accountability", b: "Every admin action — even viewing an account — is written to the audit log.", href: "/admin/audit" },
];

export default function AdminWorkflow() {
  const { users } = useAdmin();
  const [sel, setSel] = useState<number | null>(null);
  const members = users.filter((u) => !u.isAdmin);
  const funnel = useMemo(() => WORKFLOW.map((w) => ({ w, reached: members.filter((u) => u.reachedStep >= w.n).length, stuck: members.filter((u) => u.reachedStep === w.n - 1) })), [members]);
  const total = Math.max(1, members.length);
  const worst = [...funnel].slice(1).sort((a, b) => b.stuck.length - a.stuck.length)[0];
  const stuckList = sel ? funnel[sel - 1].stuck : [];

  return (
    <div>
      <h1 className="text-3xl font-semibold">Workflow</h1>
      <p className="mt-1 text-sm text-ink-3">How every account moves through the 15-step user workflow, and the extra controls only admins have.</p>

      <div className="mt-6 grid gap-6 lg:grid-cols-[1fr_340px]">
        <Card className="p-5">
          <div className="mb-4 flex flex-wrap items-baseline justify-between gap-2">
            <h2 className="text-lg font-semibold">User funnel</h2>
            {worst && <p className="text-xs text-ink-3">Biggest drop-off: <strong className="text-amber">before step {worst.w.n} · {worst.w.label}</strong> ({worst.stuck.length} users)</p>}
          </div>
          <ol className="space-y-1.5">
            {funnel.map(({ w, reached, stuck }) => {
              const st = STAGES[w.stage]; const pct = Math.round((reached / total) * 100);
              return (
                <li key={w.id}>
                  <button onClick={() => setSel(sel === w.n ? null : w.n)} aria-pressed={sel === w.n} className={cn("grid w-full grid-cols-[28px_minmax(0,150px)_1fr_auto] items-center gap-3 rounded-lg px-2 py-1.5 text-left text-sm hover:bg-stone", sel === w.n && "bg-stone")}>
                    <span className="font-mono text-xs text-ink-3">{String(w.n).padStart(2, "0")}</span>
                    <span className="truncate">{w.label}</span>
                    <span className="h-5 rounded bg-stone"><span className="block h-full rounded" style={{ width: `${pct}%`, background: st.color, opacity: 0.85 }} /></span>
                    <span className="w-20 text-right text-xs tabular-nums text-ink-3">{reached} · {pct}%{stuck.length > 0 && w.n > 1 && <span className="block text-amber">{stuck.length} stuck</span>}</span>
                  </button>
                </li>
              );
            })}
          </ol>
          <div className="mt-4 flex flex-wrap gap-3 text-xs text-ink-3">{Object.entries(STAGES).map(([k, s]) => <span key={k} className="inline-flex items-center gap-1.5"><span className="size-2.5 rounded-sm" style={{ background: s.color }} />{s.label}</span>)}</div>
        </Card>

        <Card className="h-fit p-5">
          <h2 className="flex items-center gap-2 text-lg font-semibold"><Users className="size-4" />{sel ? `Stuck before step ${sel}` : "Pick a step"}</h2>
          <p className="mt-1 text-xs text-ink-3">{sel ? `Accounts that finished step ${sel - 1} but haven't reached ${WORKFLOW[sel - 1].label} yet.` : "Click a bar to list the accounts stuck just before that step."}</p>
          <ul className="mt-3 space-y-2">
            {stuckList.map((u) => <li key={u.id}><Link href={`/admin/users/${u.id}`} className="block rounded-lg p-2 hover:bg-stone"><p className="text-sm font-medium">{u.name}</p><JourneyBar reached={u.reachedStep} /></Link></li>)}
            {sel && stuckList.length === 0 && <li className="text-sm text-ink-3">Nobody is stuck here.</li>}
          </ul>
        </Card>
      </div>

      <h2 className="mt-10 text-xl font-semibold">Admin workflow vs. user workflow</h2>
      <p className="mt-1 text-sm text-ink-3">Users follow the 15 steps on their own data. Admins see all of it, across every account, and get these extra controls.</p>
      <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {POWERS.map(({ icon: Icon, t, b, href }, i) => (
          <Link key={t} href={href} className="group rounded-xl border border-line bg-card p-4 shadow-[var(--shadow-card)] transition-shadow hover:shadow-[var(--shadow-lift)]">
            <div className="mb-3 flex items-center justify-between"><span className="flex size-9 items-center justify-center rounded-lg bg-accent-soft text-accent"><Icon className="size-4" /></span><span className="font-mono text-xs text-ink-3">A{i + 1}</span></div>
            <h3 className="text-sm font-semibold group-hover:text-accent">{t}</h3>
            <p className="mt-1 text-xs leading-relaxed text-ink-3">{b}</p>
          </Link>
        ))}
      </div>
    </div>
  );
}
