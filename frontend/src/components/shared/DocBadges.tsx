import { PRIORITY_CLASS, PRIORITY_LABEL, STATUS_CLASS, STATUS_LABEL } from "@/lib/documents";
import { cn } from "@/lib/utils";
import type { DocStatus, Priority } from "@/types";

export function StatusBadge({ status }: { status: DocStatus }) {
  return (
    <span className={cn("inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold", STATUS_CLASS[status])}>
      {STATUS_LABEL[status]}
    </span>
  );
}

export function PriorityText({ priority }: { priority: Priority }) {
  return <span className={cn("text-sm", PRIORITY_CLASS[priority])}>{PRIORITY_LABEL[priority]}</span>;
}

/** Red outline badge for documents past their due date. */
export function OverdueBadge() {
  return (
    <span className="inline-flex items-center rounded-full border border-status-rejected px-2 py-0.5 text-xs font-semibold text-status-rejected">
      Overdue
    </span>
  );
}

/** Purple badge: a transfer is waiting to be confirmed. */
export function PendingBadge() {
  return (
    <span className="inline-flex items-center rounded-full bg-status-pending/15 px-2 py-0.5 text-xs font-semibold text-status-pending">
      Pending transfer
    </span>
  );
}
