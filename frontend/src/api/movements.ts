// Types for transfers ("movements"), notifications and the audit log (Phase 4).

export type MovementStatus = "pending" | "acknowledged" | "rejected" | "cancelled";

/** One hand-over of a document from one person to another. */
export interface Movement {
  id: string;
  document_id: string;
  document_tracking_number: string;
  document_title: string;
  status: MovementStatus;
  from_user_id: string | null;
  from_user_name: string | null;
  to_user_id: string;
  to_user_name: string | null;
  from_department_name: string | null;
  to_department_name: string | null;
  moved_by: string;
  moved_by_name: string | null;
  moved_at: string;
  remarks: string | null;
  new_due_date: string | null;
  acknowledged_at: string | null;
  acknowledged_by_name: string | null;
  rejection_reason: string | null;
  closed_at: string | null;
  time_to_acknowledge: string | null; // already formatted by the backend, e.g. "2h 5m"
  time_held: string | null;
  is_current_holding: boolean;
}

export interface Notification {
  id: string;
  type: string;
  title: string;
  message: string;
  link: string | null;
  is_read: boolean;
  created_at: string;
}

export interface AuditEntry {
  id: string;
  user_id: string | null;
  user_name: string | null;
  action: string; // e.g. "document.created"
  entity_type: string;
  entity_id: string | null;
  details: Record<string, unknown>;
  ip_address: string | null;
  user_agent: string | null;
  created_at: string;
}

export const MOVEMENT_LABEL: Record<MovementStatus, string> = {
  pending: "Waiting",
  acknowledged: "Received",
  rejected: "Refused",
  cancelled: "Called back",
};

/** Turn details like {"from": "received", "to": "in_review"} into "from: received · to: in_review". */
export const describeDetails = (d: Record<string, unknown>) =>
  Object.entries(d ?? {})
    .filter(([, v]) => v !== null && v !== undefined && v !== "")
    .map(([k, v]) => `${k.replace(/_/g, " ")}: ${typeof v === "object" ? JSON.stringify(v) : String(v)}`)
    .join(" · ");
