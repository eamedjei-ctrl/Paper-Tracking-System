/*
 * Inbox: documents people have sent you that you still need to confirm,
 * and (on the "Sent" tab) transfers you sent that are still waiting.
 */
import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { fmtDay } from "../api/documents";
import type { Movement } from "../api/movements";
import type { Page } from "../api/types";
import { FormError } from "../components/FormError";
import { useToast } from "../components/Toast";
import { fmtDateTime } from "../utils";

type Tab = "pending" | "sent";

export default function Inbox() {
  const toast = useToast();
  const [tab, setTab] = useState<Tab>("pending");
  const [data, setData] = useState<Page<Movement> | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [rejecting, setRejecting] = useState<string | null>(null); // movement id with the reason box open
  const [reason, setReason] = useState("");

  const load = useCallback(() => {
    setError(null);
    api<Page<Movement>>(`/movements/${tab}?size=100`).then(setData).catch(setError);
  }, [tab]);
  useEffect(() => {
    setData(null);
    load();
  }, [load]);

  const act = async (fn: () => Promise<unknown>, ok: string) => {
    setError(null);
    try {
      await fn();
      toast(ok);
      setRejecting(null);
      setReason("");
    } catch (e) {
      setError(e);
    }
    load();
  };

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Inbox</h1>
          <p>Confirm documents when they physically reach you.</p>
        </div>
      </div>

      <div className="tabs" role="tablist">
        <button role="tab" aria-selected={tab === "pending"} className={tab === "pending" ? "active" : ""} onClick={() => setTab("pending")}>Waiting for me</button>
        <button role="tab" aria-selected={tab === "sent"} className={tab === "sent" ? "active" : ""} onClick={() => setTab("sent")}>Sent</button>
      </div>

      <FormError error={error} />

      <div className="stack" style={{ marginTop: 12 }}>
        {data?.items.map((m) => (
          <div key={m.id} className="card movement">
            <div className="movement-main">
              <Link to={`/documents/${m.document_id}`} className="mono">{m.document_tracking_number}</Link>
              <strong>{m.document_title}</strong>
              <span className="muted">
                {tab === "pending" ? `From ${m.from_user_name ?? "someone"}` : `To ${m.to_user_name ?? "someone"}`} · sent {fmtDateTime(m.moved_at)}
                {m.new_due_date && ` · new due date ${fmtDay(m.new_due_date)}`}
              </span>
              {m.remarks && <span>“{m.remarks}”</span>}
            </div>

            {tab === "pending" ? (
              rejecting === m.id ? (
                <form className="reject-form" onSubmit={(e) => { e.preventDefault(); act(() => api(`/movements/${m.id}/reject`, { method: "POST", body: { reason: reason.trim() } }), "Refused — the sender keeps it"); }}>
                  <label>Why are you refusing it?<input required autoFocus value={reason} onChange={(e) => setReason(e.target.value)} /></label>
                  <div className="actions" style={{ justifyContent: "flex-start" }}>
                    <button className="danger" type="submit" disabled={!reason.trim()}>Refuse</button>
                    <button type="button" onClick={() => setRejecting(null)}>Cancel</button>
                  </div>
                </form>
              ) : (
                <div className="actions">
                  <button className="primary" onClick={() => act(() => api(`/movements/${m.id}/acknowledge`, { method: "POST" }), "Received — you now hold it")}>I have it</button>
                  <button className="danger" onClick={() => { setRejecting(m.id); setReason(""); }}>Refuse…</button>
                </div>
              )
            ) : (
              <div className="actions">
                <button onClick={() => act(() => api(`/movements/${m.id}/cancel`, { method: "POST" }), "Transfer called back")}>Call back</button>
              </div>
            )}
          </div>
        ))}
        {data && data.items.length === 0 && (
          <div className="card empty">{tab === "pending" ? "Nothing waiting for you." : "No transfers waiting on anyone."}</div>
        )}
        {!data && !error && <div className="loading">Loading…</div>}
      </div>
    </>
  );
}
