"use client";
import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { WORKFLOW } from "./workflow";

export type ReadingStatus = "unread" | "in_progress" | "read" | "revisit";
export interface UserPaper { id: string; title: string; status: ReadingStatus; progress: number; addedAt: string }
export interface Session { id: string; device: string; location: string; ip: string; at: string; current: boolean }
export interface AdminNote { id: string; by: string; text: string; at: string }
export interface AdminUser {
  id: string; email: string; name: string; researchRole: string | null; joinedAt: string; lastSignInAt: string | null; confirmed: boolean;
  plan: "standard" | "premium"; subStatus: string; papers: number; storageBytes: number; blockedAt: string | null; blockedReason: string | null; isAdmin: boolean;
  /** Highest workflow step (1–15) this account has reached. */
  reachedStep: number;
  library: UserPaper[]; collections: string[]; sessions: Session[]; adminNotes: AdminNote[];
  paperLimit: number | null; online: boolean;
}
/** `step` is a workflow step id from lib/workflow.ts. `detail` is metadata only (paper titles, counts) — never note text. */
export interface AdminEvent { id: string; user: string; userId: string; kind: string; step: string; detail: string; device: string; at: string; live?: boolean }
export type AuditAction = "block" | "unblock" | "view_user" | "change_plan" | "force_signout" | "send_notice" | "reset_password" | "export_user" | "admin_note" | "set_limit";
export interface AuditEntry { id: string; admin_email: string; action: AuditAction; target_email: string | null; target_user_id: string | null; reason: string | null; at: string }
export interface Overview { totals: { users: number; blocked: number; papers: number; collections: number; premium: number; pastDue: number; storageBytes: number; online: number }; signups: string[]; events: AdminEvent[]; audit: AuditEntry[] }

type Mode = "loading" | "demo" | "signed_out";
interface Ctx {
  mode: Mode; me: { email: string; role: "admin" | "owner" } | null;
  users: AdminUser[]; overview: Overview | null; error: string;
  live: boolean; setLive: (v: boolean) => void;
  refresh: () => Promise<void>;
  setBlocked: (id: string, block: boolean, reason?: string) => Promise<void>;
  setPlan: (id: string, plan: AdminUser["plan"]) => void;
  setLimit: (id: string, limit: number | null) => void;
  forceSignOut: (id: string) => void;
  sendNotice: (id: string, message: string) => void;
  resetPassword: (id: string) => void;
  addNote: (id: string, text: string) => void;
  logView: (id: string) => void;
  logExport: (id: string) => void;
  enterDemo: () => void; signOut: () => Promise<void>;
}
const AdminCtx = createContext<Ctx | null>(null);
export const useAdmin = () => { const c = useContext(AdminCtx); if (!c) throw new Error("useAdmin outside provider"); return c; };
const KEY = "papertrail-admin-demo-v2";

/* ---------- Demo dataset (fictional accounts, example.* domains) ---------- */
const FIRST = ["Ama", "Kofi", "Lena", "Ravi", "Mei", "Tomas", "Zara", "Owen", "Nadia", "Yusuf", "Ines", "Daniel", "Priya", "Jonah", "Sofia", "Kwame", "Hana", "Leo", "Aisha", "Marco", "Esi", "Felix", "Noor", "Grace"];
const LAST = ["Mensah", "Boateng", "Fischer", "Iyer", "Chen", "Novak", "Ali", "Hughes", "Haddad", "Demir", "Costa", "Okafor", "Nair", "Reed", "Rossi", "Asante", "Sato", "Laurent", "Bello", "Conti", "Owusu", "Weber", "Rahman", "Adjei"];
const ROLES = ["student", "researcher", "lecturer", "team", "other"];
const TITLES = ["Attention Is All You Need", "Generative Agents: Interactive Simulacra of Human Behavior", "Guidelines for Human-AI Interaction", "Trust in Automation", "Language Models are Few-Shot Learners", "Why Johnny Can't Prompt", "Direct Manipulation Interfaces", "Explanation in Artificial Intelligence", "Deep Residual Learning for Image Recognition", "BERT: Pre-training of Deep Bidirectional Transformers", "The Design of Everyday Things", "Principles of Mixed-Initiative User Interfaces", "Constitutional AI", "Mastering the Game of Go", "A Survey of Large Language Models", "Sustainable Agriculture in West Africa", "Mobile Money and Financial Inclusion", "Malaria Vector Control Strategies"];
const COLLECTIONS = ["Thesis — Chapter 2", "Lit review", "Reading group", "Course: HCI 401", "Lab: Trust & AI", "Grant proposal", "Final year project"];
const DEVICES = ["Chrome · macOS", "Safari · iPhone", "Edge · Windows", "Firefox · Ubuntu", "Chrome · Android", "Safari · iPad"];
const PLACES = ["Accra, GH", "Kumasi, GH", "London, UK", "Berlin, DE", "Lagos, NG", "Toronto, CA", "Bangalore, IN", "Tokyo, JP"];

/** What a user does at each workflow step, turned into an event. */
const STEP_ACTIONS: Record<string, { kind: string; text: (t: string, c: string) => string }[]> = {
  landing: [{ kind: "visit", text: () => "Viewed the landing page" }],
  demo: [{ kind: "visit", text: () => "Opened the demo workspace" }],
  auth: [{ kind: "signin", text: () => "Signed in" }],
  onboarding: [{ kind: "onboarding", text: () => "Completed onboarding" }],
  dashboard: [{ kind: "visit", text: () => "Opened the dashboard" }],
  add: [{ kind: "added", text: (t) => `Added “${t}”` }, { kind: "doi", text: (t) => `Looked up a DOI for “${t}”` }],
  review: [{ kind: "import", text: () => `Imported references from BibTeX (${3 + (Date.now() % 9)} items)` }, { kind: "duplicate", text: (t) => `Skipped a duplicate of “${t}”` }],
  library: [{ kind: "search", text: () => "Searched and filtered the library" }],
  paper: [{ kind: "status", text: (t) => `Marked “${t}” as In progress` }, { kind: "upload", text: (t) => `Uploaded the PDF for “${t}”` }],
  notes: [{ kind: "note", text: (t) => `Edited notes on “${t}”` }, { kind: "status", text: (t) => `Marked “${t}” as Read` }],
  views: [{ kind: "view", text: () => "Saved a view “Unread · high priority”" }],
  collections: [{ kind: "collection", text: (t, c) => `Added “${t}” to ${c}` }],
  reminders: [{ kind: "reminder", text: (t) => `Set a reminder for “${t}”` }],
  shared: [{ kind: "comment", text: (t) => `Commented on “${t}” in a shared project` }],
  export: [{ kind: "export", text: (_t, c) => `Exported an APA bibliography from ${c}` }],
};

function rng(seed: number) { return () => ((seed = (seed * 16807) % 2147483647) / 2147483647); }
const pick = <T,>(r: () => number, a: T[]) => a[Math.floor(r() * a.length)];

function makeEvent(r: () => number, u: AdminUser, at: number, stepN?: number, live = false): AdminEvent {
  const n = stepN ?? 1 + Math.floor(r() * u.reachedStep);
  const s = WORKFLOW[Math.min(n, WORKFLOW.length) - 1];
  const a = pick(r, STEP_ACTIONS[s.id]);
  const title = u.library.length ? pick(r, u.library).title : pick(r, TITLES);
  const col = u.collections.length ? pick(r, u.collections) : "a collection";
  return { id: `ev${at}${Math.floor(r() * 1e6)}`, user: u.email, userId: u.id, kind: a.kind, step: s.id, detail: a.text(title, col), device: u.sessions[0]?.device ?? pick(r, DEVICES), at: new Date(at).toISOString(), live };
}

function demoData(): { users: AdminUser[]; overview: Overview } {
  const r = rng(42); const now = Date.now(); const day = 864e5;
  const users: AdminUser[] = FIRST.map((f, i) => {
    const joined = now - Math.floor(r() * 120) * day - i * 3600e3;
    const premium = r() < 0.3;
    const reachedStep = i === 0 ? 15 : Math.max(3, Math.min(15, Math.round(3 + r() * 13)));
    const n = reachedStep >= 6 ? 2 + Math.floor(r() * 8) : 0;
    const library: UserPaper[] = Array.from({ length: n }, (_, k) => {
      const status = pick(r, ["unread", "in_progress", "read", "revisit"] as ReadingStatus[]);
      return { id: `p${i}-${k}`, title: TITLES[(i * 3 + k) % TITLES.length], status, progress: status === "read" ? 100 : status === "unread" ? 0 : Math.floor(r() * 90) + 5, addedAt: new Date(now - Math.floor(r() * 60) * day).toISOString() };
    });
    const papers = Math.max(n, Math.floor(r() * (premium ? 400 : 190)));
    const sessions: Session[] = Array.from({ length: 1 + Math.floor(r() * 3) }, (_, k) => ({ id: `s${i}-${k}`, device: pick(r, DEVICES), location: pick(r, PLACES), ip: `102.${Math.floor(r() * 255)}.${Math.floor(r() * 255)}.${Math.floor(r() * 255)}`, at: new Date(now - k * day * (1 + r() * 5)).toISOString(), current: k === 0 }));
    return {
      id: `u${i + 1}`, email: `${f.toLowerCase()}.${LAST[i].toLowerCase()}@example.edu`, name: `${f} ${LAST[i]}`, researchRole: ROLES[i % 5],
      joinedAt: new Date(joined).toISOString(), lastSignInAt: r() < 0.9 ? new Date(now - Math.floor(r() * 20) * day).toISOString() : null, confirmed: r() < 0.92,
      plan: premium ? "premium" : "standard", subStatus: premium ? (r() < 0.15 ? "past_due" : "active") : "none", papers, storageBytes: Math.floor(papers * r() * 2.5e6),
      blockedAt: null, blockedReason: null, isAdmin: i === 0, reachedStep, library,
      collections: reachedStep >= 12 ? COLLECTIONS.filter(() => r() < 0.35).slice(0, 3) : [], sessions, adminNotes: [], paperLimit: null, online: r() < 0.3,
    };
  });
  users[0].email = "admin@papertrail.example"; users[0].name = "Demo Admin";
  users[7].blockedAt = new Date(now - 3 * day).toISOString(); users[7].blockedReason = "Automated bulk sign-ups from the same address"; users[7].online = false;
  const events: AdminEvent[] = [];
  for (const u of users.slice(1)) {
    // A journey through the workflow, oldest first, then a few repeat actions.
    for (let s = 1; s <= u.reachedStep; s++) events.push(makeEvent(r, u, new Date(u.joinedAt).getTime() + s * 3600e3 * (1 + r() * 20), s));
    for (let k = 0; k < 4; k++) events.push(makeEvent(r, u, now - Math.floor(r() * 14 * day)));
  }
  events.sort((a, b) => b.at.localeCompare(a.at));
  const audit: AuditEntry[] = [{ id: "a1", admin_email: users[0].email, action: "block", target_email: users[7].email, target_user_id: users[7].id, reason: users[7].blockedReason, at: users[7].blockedAt! }];
  return { users, overview: { totals: { users: 0, blocked: 0, papers: 0, collections: 0, premium: 0, pastDue: 0, storageBytes: 0, online: 0 }, signups: users.map((u) => u.joinedAt), events, audit } };
}
function totals(users: AdminUser[], o: Overview): Overview {
  return { ...o, totals: {
    users: users.length, blocked: users.filter((u) => u.blockedAt).length, papers: users.reduce((n, u) => n + u.papers, 0), collections: users.reduce((n, u) => n + u.collections.length, 0),
    premium: users.filter((u) => u.plan === "premium" && u.subStatus !== "canceled").length, pastDue: users.filter((u) => u.subStatus === "past_due").length, storageBytes: users.reduce((n, u) => n + u.storageBytes, 0),
    online: users.filter((u) => u.online && !u.blockedAt).length,
  } };
}

export function AdminProvider({ children }: { children: React.ReactNode }) {
  const [mode, setMode] = useState<Mode>("loading");
  const [me, setMe] = useState<Ctx["me"]>(null);
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [overview, setOverview] = useState<Overview | null>(null);
  const [live, setLive] = useState(true);
  const state = useRef({ users, overview }); state.current = { users, overview };
  const error = "";

  const init = useCallback(async () => {
    const raw = localStorage.getItem(KEY);
    if (raw) { try { const d = JSON.parse(raw); setUsers(d.users); setOverview(totals(d.users, d.overview)); setMe({ email: "admin@papertrail.example", role: "owner" }); setMode("demo"); return; } catch { localStorage.removeItem(KEY); } }
    setMode("signed_out");
  }, []);
  useEffect(() => { init(); }, [init]);

  const persist = useCallback((u: AdminUser[], o: Overview) => {
    const trimmed = { ...o, events: o.events.slice(0, 600) };
    try { localStorage.setItem(KEY, JSON.stringify({ users: u, overview: trimmed })); } catch { /* storage full: keep in memory */ }
    setUsers(u); setOverview(totals(u, trimmed));
  }, []);

  // Simulated live feed: an active account does something every few seconds.
  useEffect(() => {
    if (mode !== "demo" || !live) return;
    const r = rng(Date.now() % 2147483647 || 7);
    const t = setInterval(() => {
      const { users: us, overview: o } = state.current;
      if (!o) return;
      const active = us.filter((u) => !u.blockedAt && !u.isAdmin);
      if (!active.length) return;
      const u = pick(r, active);
      const ev = makeEvent(r, u, Date.now(), undefined, true);
      const nu = us.map((x) => (x.id === u.id ? { ...x, online: true, lastSignInAt: x.lastSignInAt ?? ev.at } : x));
      persist(nu, { ...o, events: [ev, ...o.events] });
    }, 4000);
    return () => clearInterval(t);
  }, [mode, live, persist]);

  const audit = (action: AuditAction, target: AdminUser, reason: string | null, nu: AdminUser[] = state.current.users) => {
    const o = state.current.overview!;
    const entry: AuditEntry = { id: `a${Date.now()}${Math.random().toString(36).slice(2, 6)}`, admin_email: me?.email ?? "admin", action, target_email: target.email, target_user_id: target.id, reason, at: new Date().toISOString() };
    persist(nu, { ...o, audit: [entry, ...o.audit] });
  };
  const patch = (id: string, fn: (u: AdminUser) => Partial<AdminUser>) => state.current.users.map((u) => (u.id === id ? { ...u, ...fn(u) } : u));
  const find = (id: string) => state.current.users.find((u) => u.id === id);

  const value: Ctx = {
    mode, me, users, overview, error, live, setLive,
    refresh: async () => {},
    setBlocked: async (id, block, reason) => {
      const target = find(id);
      if (!target) return;
      if (target.isAdmin && block) throw new Error("You can't block your own account");
      const at = new Date().toISOString();
      audit(block ? "block" : "unblock", target, reason ?? null, patch(id, () => ({ blockedAt: block ? at : null, blockedReason: block ? reason ?? null : null, online: block ? false : target.online })));
    },
    setPlan: (id, plan) => { const t = find(id); if (t) audit("change_plan", t, `${t.plan} → ${plan}`, patch(id, () => ({ plan, subStatus: plan === "premium" ? "active" : "none" }))); },
    setLimit: (id, limit) => { const t = find(id); if (t) audit("set_limit", t, limit ? `Paper limit set to ${limit}` : "Paper limit reset to plan default", patch(id, () => ({ paperLimit: limit }))); },
    forceSignOut: (id) => { const t = find(id); if (t) audit("force_signout", t, `Ended ${t.sessions.length} session(s)`, patch(id, () => ({ online: false, sessions: [] }))); },
    sendNotice: (id, message) => { const t = find(id); if (t) audit("send_notice", t, message); },
    resetPassword: (id) => { const t = find(id); if (t) audit("reset_password", t, "Password reset email sent"); },
    addNote: (id, text) => { const t = find(id); if (t) audit("admin_note", t, text, patch(id, (u) => ({ adminNotes: [{ id: `n${Date.now()}`, by: me?.email ?? "admin", text, at: new Date().toISOString() }, ...u.adminNotes] }))); },
    logView: (id) => { const t = find(id); if (t) audit("view_user", t, null); },
    logExport: (id) => { const t = find(id); if (t) audit("export_user", t, "Downloaded account data (JSON)"); },
    enterDemo: () => { const d = demoData(); localStorage.setItem(KEY, JSON.stringify(d)); setUsers(d.users); setOverview(totals(d.users, d.overview)); setMe({ email: "admin@papertrail.example", role: "owner" }); setMode("demo"); },
    signOut: async () => {
      localStorage.removeItem(KEY);
      setMode("signed_out"); setMe(null); setUsers([]); setOverview(null);
    },
  };
  return <AdminCtx.Provider value={value}>{children}</AdminCtx.Provider>;
}
