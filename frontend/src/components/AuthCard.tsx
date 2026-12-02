import type { ReactNode } from "react";
import { Logo } from "./Logo";

/** The centered card used by login, signup and the other signed-out pages. */
export function AuthCard({ title, sub, children, foot }: { title: string; sub?: string; children: ReactNode; foot?: ReactNode }) {
  return (
    <div className="auth">
      <main className="auth-card">
        <div className="brand">
          <Logo />
          Paper Tracker
        </div>
        <h1>{title}</h1>
        {sub ? <p className="sub">{sub}</p> : <div style={{ height: 18 }} />}
        <div className="card">{children}</div>
        {foot && <p className="auth-foot">{foot}</p>}
      </main>
    </div>
  );
}
