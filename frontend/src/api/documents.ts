// Types and rules for departments and documents (Phase 3).
import type { BadgeColor } from "../utils";

export interface Department {
  id: string;
  organization_id: string;
  name: string;
  code: string | null;
  location: string | null;
  head_user_id: string | null;
  created_at: string;
  updated_at: string;
}

export type DocStatus = "received" | "in_review" | "approved" | "rejected" | "archived";
export type Priority = "low" | "normal" | "high" | "urgent";

export interface Doc {
  id: string;
  organization_id: string;
  tracking_number: string; // e.g. KIDO-2026-0001
  title: string;
  description: string | null;
  document_type: string | null;
  priority: Priority;
  status: DocStatus;
  is_confidential: boolean;
  created_by: string;
  current_holder_id: string | null;
  current_department_id: string | null;
  due_date: string | null; // "YYYY-MM-DD"
  is_overdue: boolean;
  last_moved_at: string | null;
  pending_movement_id: string | null; // set while a transfer is waiting to be confirmed
  created_at: string;
  updated_at: string;
}

export const STATUSES: DocStatus[] = ["received", "in_review", "approved", "rejected", "archived"];
export const PRIORITIES: Priority[] = ["low", "normal", "high", "urgent"];

/**
 * Which status a document may move to next. This mirrors the backend's rules,
 * so we only offer buttons that will work. (The backend still checks.)
 */
export const NEXT_STATUS: Record<DocStatus, DocStatus[]> = {
  received: ["in_review"],
  in_review: ["approved", "rejected"],
  rejected: ["in_review", "archived"],
  approved: ["archived"],
  archived: [],
};

export const STATUS_LABEL: Record<DocStatus, string> = {
  received: "Received",
  in_review: "In review",
  approved: "Approved",
  rejected: "Rejected",
  archived: "Archived",
};

export const STATUS_COLOR: Record<DocStatus, BadgeColor> = {
  received: "",
  in_review: "amber",
  approved: "green",
  rejected: "red",
  archived: "",
};

export const PRIORITY_COLOR: Record<Priority, BadgeColor> = { low: "", normal: "", high: "amber", urgent: "red" };

/** Show a "YYYY-MM-DD" date without time-zone shifting it by a day. */
export const fmtDay = (d: string | null) =>
  d ? new Date(`${d}T00:00:00`).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" }) : "—";
