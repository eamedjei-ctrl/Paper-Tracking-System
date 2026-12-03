// Opens by itself when the backend answers 402 PLAN_LIMIT_REACHED (see src/api/client.ts).
import { Sparkles } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { useUiStore } from "@/stores/ui";

export function UpgradeDialog() {
  const { upgradeError, hideUpgrade } = useUiStore();
  const navigate = useNavigate();
  const details = upgradeError?.details && typeof upgradeError.details === "object" && !Array.isArray(upgradeError.details)
    ? Object.entries(upgradeError.details as Record<string, unknown>)
    : [];

  return (
    <Dialog open={!!upgradeError} onOpenChange={(open) => !open && hideUpgrade()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2"><Sparkles className="size-5 text-primary" aria-hidden="true" /> Upgrade your plan</DialogTitle>
          <DialogDescription>{upgradeError?.message ?? "You've reached a limit of your current plan."}</DialogDescription>
        </DialogHeader>
        {details.length > 0 && (
          <dl className="grid grid-cols-2 gap-x-4 gap-y-1 rounded-md bg-muted p-3 text-sm">
            {details.map(([k, v]) => (
              <div key={k} className="contents">
                <dt className="capitalize text-muted-foreground">{k.replace(/_/g, " ")}</dt>
                <dd className="font-medium">{String(v)}</dd>
              </div>
            ))}
          </dl>
        )}
        <DialogFooter>
          <Button variant="outline" onClick={hideUpgrade}>Not now</Button>
          <Button onClick={() => { hideUpgrade(); navigate("/billing"); }}>See plans</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
