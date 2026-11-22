"use client";
import { useMemo, useState } from "react";
import { Pause, Play } from "lucide-react";
import { useAdmin } from "@/lib/admin";
import { WORKFLOW, STAGES } from "@/lib/workflow";
import { EventRow } from "@/components/admin-ui";
import { Button, Card, inputCls } from "@/components/ui";
import { cn } from "@/lib/util";

export default function AdminActivity() {
  const { overview, users, live, setLive } = useAdmin();
  const [step, setStep] = useState(""); const [q, setQ] = useState("");
  const all = overview?.events ?? [];
  const list = useMemo(() => all.filter((e) => (!step || e.step === step) && (!q || e.user.toLowerCase().includes(q.toLowerCase()) || e.detail.toLowerCase().includes(q.toLowerCase()))).slice(0, 200), [all, step, q]);
  const byStage = useMemo(() => { const m: Record<string, number> = {}; all.forEach((e) => { const s = WORKFLOW.find((w) => w.id === e.step)?.stage; if (s) m[s] = (m[s] ?? 0) + 1; }); return m; }, [all]);
  const max = Math.max(1, ...Object.values(byStage));
  const online = users.filter((u) => u.online && !u.blockedAt);
  return (
    <div>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="flex items-center gap-3 text-3xl font-semibold">Live activity {live && <span className="live-dot size-2.5 rounded-full bg-mint text-mint" aria-label="Live" />}</h1>
          <p className="mt-1 text-sm text-ink-3">Every action from every account, tagged with its workflow step. Note text is never shown.</p>
        </div>
        <Button size="sm" onClick={() => setLive(!live)}>{live ? <><Pause className="size-3.5" />Pause feed</> : <><Play className="size-3.5" />Resume feed</>}</Button>
      </div>
      <div className="mt-6 grid gap-6 lg:grid-cols-[1fr_300px]">
        <div className="min-w-0">
          <div className="mb-3 flex flex-col gap-2 sm:flex-row">
            <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Filter by user or action" aria-label="Filter activity" className={cn(inputCls, "h-10")} />
            <select value={step} onChange={(e) => setStep(e.target.value)} aria-label="Filter by workflow step" className={cn(inputCls.replace("w-full ", ""), "h-10 sm:w-60")}><option value="">All workflow steps</option>{WORKFLOW.map((w) => <option key={w.id} value={w.id}>{w.n}. {w.label}</option>)}</select>
          </div>
          <Card className="divide-y divide-line overflow-hidden">
            {list.map((e) => <EventRow key={e.id} e={e} />)}
            {list.length === 0 && <p className="px-4 py-10 text-center text-sm text-ink-3">No matching activity.</p>}
          </Card>
        </div>
        <div className="space-y-4">
          <Card className="p-5">
            <h2 className="mb-3 text-sm font-semibold">Online now · {online.length}</h2>
            <ul className="space-y-2">{online.slice(0, 8).map((u) => <li key={u.id}><a href={`/admin/users/${u.id}`} className="flex items-center gap-2 text-sm hover:text-accent"><span className="size-2 rounded-full bg-mint" />{u.name}</a></li>)}</ul>
          </Card>
          <Card className="p-5">
            <h2 className="mb-3 text-sm font-semibold">By workflow stage</h2>
            <ul className="space-y-2.5">{Object.entries(STAGES).map(([k, s]) => <li key={k}><div className="flex justify-between text-xs"><span>{s.label}</span><span className="tabular-nums text-ink-3">{byStage[k] ?? 0}</span></div><div className="mt-1 h-1.5 rounded-full bg-stone"><div className="h-full rounded-full" style={{ width: `${((byStage[k] ?? 0) / max) * 100}%`, background: s.color }} /></div></li>)}</ul>
          </Card>
        </div>
      </div>
    </div>
  );
}
