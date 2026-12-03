import { Link } from "react-router-dom";
import { daysUntil } from "@/lib/format";
import { useAuthStore } from "@/stores/auth";

/** "X days left in your free trial — Choose a plan", shown while the organization is on trial. */
export function TrialBanner() {
  const org = useAuthStore((s) => s.user?.organization);
  if (!org?.trial_ends_at) return null;
  const days = daysUntil(org.trial_ends_at);
  const text = days > 0 ? `${days} day${days === 1 ? "" : "s"} left in your free trial` : "Your free trial has ended";
  return (
    <div role="status" className={`flex flex-wrap items-center justify-center gap-x-2 px-4 py-2 text-center text-sm ${days <= 3 ? "bg-status-review/15" : "bg-accent"}`}>
      <span>{text} —</span>
      <Link to="/billing" className="font-semibold text-primary underline-offset-4 hover:underline">Choose a plan</Link>
    </div>
  );
}
