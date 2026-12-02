/*
 * The bell in the sidebar / top bar. Checks the unread count every 30 seconds,
 * and opens a small list of notifications when clicked.
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client";
import type { Notification } from "../api/movements";
import type { Page } from "../api/types";
import { fmtDateTime } from "../utils";

export function NotificationBell() {
  const navigate = useNavigate();
  const [count, setCount] = useState(0);
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState<Notification[]>([]);
  const box = useRef<HTMLDivElement>(null);

  const refreshCount = useCallback(() => {
    api<{ unread: number }>("/notifications/unread-count")
      .then((d) => setCount(d.unread))
      .catch(() => {});
  }, []);

  // Poll every 30 seconds.
  useEffect(() => {
    refreshCount();
    const t = window.setInterval(refreshCount, 30_000);
    return () => window.clearInterval(t);
  }, [refreshCount]);

  const loadList = () => api<Page<Notification>>("/notifications?size=20").then((d) => setItems(d.items)).catch(() => {});

  const toggle = () => {
    if (!open) loadList();
    setOpen(!open);
  };

  // Close when clicking outside or pressing Escape.
  useEffect(() => {
    if (!open) return;
    const onClick = (e: MouseEvent) => box.current && !box.current.contains(e.target as Node) && setOpen(false);
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", onClick);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onClick);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const openOne = async (n: Notification) => {
    if (!n.is_read) await api(`/notifications/${n.id}/read`, { method: "PATCH" }).catch(() => {});
    refreshCount();
    setOpen(false);
    if (n.link) navigate(n.link.replace(/^https?:\/\/[^/]+/, "")); // links may be full URLs; we only need the path
  };

  const readAll = async () => {
    await api("/notifications/read-all", { method: "POST" }).catch(() => {});
    setItems(items.map((n) => ({ ...n, is_read: true })));
    setCount(0);
  };

  return (
    <div className="bell" ref={box}>
      <button className="small" onClick={toggle} aria-expanded={open} aria-haspopup="true"
        aria-label={count ? `Notifications, ${count} unread` : "Notifications"}>
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path d="M6 16V11a6 6 0 1 1 12 0v5l2 2H4z M10 20a2 2 0 0 0 4 0" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" />
        </svg>
        {count > 0 && <span className="bell-count">{count > 99 ? "99+" : count}</span>}
      </button>
      {open && (
        <div className="bell-panel card" role="dialog" aria-label="Notifications">
          <div className="bell-head">
            <strong>Notifications</strong>
            {items.some((n) => !n.is_read) && <button className="small" onClick={readAll}>Mark all read</button>}
          </div>
          {items.length === 0 && <p className="muted" style={{ margin: 0 }}>Nothing yet.</p>}
          <ul>
            {items.map((n) => (
              <li key={n.id}>
                <button className={`bell-item ${n.is_read ? "" : "unread"}`} onClick={() => openOne(n)}>
                  <strong>{n.title}</strong>
                  <span>{n.message}</span>
                  <span className="muted">{fmtDateTime(n.created_at)}</span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
