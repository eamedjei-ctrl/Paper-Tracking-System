import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { ApiError, api } from "../api/client";
import type { Doc } from "../api/documents";

/** "Track a number" box: type KIDO-2026-0001, jump to that document's page. */
export function TrackBox() {
  const navigate = useNavigate();
  const [number, setNumber] = useState("");
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const n = number.trim().toUpperCase();
    if (!n) return;
    setBusy(true);
    setMsg("");
    try {
      const doc = await api<Doc>(`/documents/by-tracking/${encodeURIComponent(n)}`);
      setNumber("");
      navigate(`/documents/${doc.id}`);
    } catch (err) {
      setMsg(err instanceof ApiError && err.status === 404 ? "No document with that number" : err instanceof Error ? err.message : "Lookup failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className="track" onSubmit={submit} role="search" aria-label="Track a document">
      <label className="sr-only" htmlFor="track-input">Tracking number</label>
      <input id="track-input" className="mono" placeholder="Track a number, e.g. ABC-2026-0001" value={number}
        onChange={(e) => setNumber(e.target.value)} aria-describedby="track-msg" />
      <button type="submit" disabled={busy}>Track</button>
      <span id="track-msg" className="track-msg" role="status">{msg}</span>
    </form>
  );
}
