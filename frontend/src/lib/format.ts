// Date and money formatting. Ghana time (Africa/Accra) everywhere.
import { TZDate } from "@date-fns/tz";
import { format, formatDistanceToNow } from "date-fns";

export const TIME_ZONE = "Africa/Accra";

/** "2 Dec 2026, 10:42am" */
export function formatDateTime(iso: string | null | undefined) {
  if (!iso) return "—";
  return format(new TZDate(iso, TIME_ZONE), "d MMM yyyy, h:mmaaa");
}

/** "2 Dec 2026" */
export function formatDate(iso: string | null | undefined) {
  if (!iso) return "—";
  return format(new TZDate(iso, TIME_ZONE), "d MMM yyyy");
}

/** "3 hours ago" */
export function formatRelative(iso: string | null | undefined) {
  if (!iso) return "";
  return formatDistanceToNow(new Date(iso), { addSuffix: true });
}

/** "GHS 150.00" */
export function formatMoney(amount: number) {
  return `GHS ${amount.toLocaleString("en-GH", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

/** Whole days from now until `iso` (negative if it has passed). */
export function daysUntil(iso: string) {
  return Math.ceil((new Date(iso).getTime() - Date.now()) / 86_400_000);
}
