/*
 * The frame around every signed-in page: a sidebar on wide screens,
 * and a top bar with a page picker on phones. The current page renders in <Outlet />.
 */
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import type { Role } from "../api/types";
import { atLeast, cap } from "../utils";
import { Logo } from "./Logo";
import { NotificationBell } from "./NotificationBell";
import { TrackBox } from "./TrackBox";

const NAV: { to: string; label: string; min?: Role; soon?: boolean }[] = [
  { to: "/", label: "Overview" },
  { to: "/inbox", label: "Inbox" },
  { to: "/documents", label: "Documents" },
  { to: "/departments", label: "Departments" },
  { to: "/users", label: "People" },
  { to: "/invitations", label: "Invitations", min: "admin" },
  { to: "/audit", label: "Audit log", min: "admin" },
  { to: "/organization", label: "Organization" },
  { to: "/account", label: "My account" },
];

export function Layout() {
  const { me, logout } = useAuth();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  if (!me) return null; // ProtectedRoute already handles this case

  const items = NAV.filter((n) => !n.min || atLeast(me.role, n.min));
  const signOut = async () => {
    await logout();
    navigate("/login");
  };

  return (
    <div className="shell">
      <aside className="side">
        <div className="brand">
          <Logo />
          Paper Tracker
          <span style={{ marginLeft: "auto" }}><NotificationBell /></span>
        </div>
        <nav className="nav" aria-label="Main">
          {items.map((n) => (
            <NavLink key={n.to} to={n.to} end={n.to === "/"} className={({ isActive }) => (isActive ? "active" : "")}>
              {n.label}
              {n.soon && <span className="soon">Soon</span>}
            </NavLink>
          ))}
        </nav>
        <div className="side-foot">
          <div>
            <strong>{me.full_name}</strong>
            <div className="muted">
              {me.organization.name} · {cap(me.role)}
            </div>
          </div>
          <button className="small" onClick={signOut}>
            Sign out
          </button>
        </div>
      </aside>

      <div>
        <div className="topbar">
          <div className="brand">
            <Logo />
          </div>
          <select aria-label="Go to page" value={items.find((n) => n.to !== "/" && pathname.startsWith(n.to))?.to ?? "/"} onChange={(e) => navigate(e.target.value)}>
            {items.map((n) => (
              <option key={n.to} value={n.to}>
                {n.label}
              </option>
            ))}
          </select>
          <NotificationBell />
          <button className="small" onClick={signOut}>
            Sign out
          </button>
        </div>
        <main className="main">
          <TrackBox />
          <Outlet />
        </main>
      </div>
    </div>
  );
}
