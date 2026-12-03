// Everything the interface needs to know about document statuses, priorities and sorting.
import type { DocStatus, Priority } from "@/types";

export const STATUSES: DocStatus[] = ["received", "in_review", "approved", "rejected", "archived"];
export const PRIORITIES: Priority[] = ["low", "normal", "high", "urgent"];

export const STATUS_LABEL: Record<DocStatus, string> = {
  received: "Received",
  in_review: "In review",
  approved: "Approved",
  rejected: "Rejected",
  archived: "Archived",
};

// Received = blue, In review = amber, Approved = green, Rejected = red, Archived = grey.
export const STATUS_CLASS: Record<DocStatus, string> = {
  received: "bg-status-received/15 text-status-received",
  in_review: "bg-status-review/15 text-status-review",
  approved: "bg-status-approved/15 text-status-approved",
  rejected: "bg-status-rejected/15 text-status-rejected",
  archived: "bg-status-archived/15 text-status-archived",
};

export const PRIORITY_LABEL: Record<Priority, string> = { low: "Low", normal: "Normal", high: "High", urgent: "Urgent" };
export const PRIORITY_CLASS: Record<Priority, string> = {
  low: "text-muted-foreground",
  normal: "text-foreground",
  high: "text-status-review",
  urgent: "text-status-rejected font-semibold",
};

/** Sort options the backend supports (it has no title sort yet, so that one is left out). */
export const SORTS = [
  { value: "-created_at", label: "Newest first" },
  { value: "created_at", label: "Oldest first" },
  { value: "due_date", label: "Due date (soonest)" },
  { value: "-priority", label: "Priority (most urgent)" },
] as const;

export const PAGE_SIZES = [10, 25, 50] as const;
