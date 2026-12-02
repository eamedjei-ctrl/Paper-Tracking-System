import { AlertCircle } from "lucide-react";
import { toApiError } from "@/api/errors";

/** Red box showing a backend error message (and any per-field validation messages). */
export function ApiErrorAlert({ error }: { error: unknown }) {
  if (!error) return null;
  const e = toApiError(error);
  return (
    <div role="alert" className="flex gap-2 rounded-md border border-destructive/30 bg-destructive/10 p-3 text-sm text-destructive">
      <AlertCircle className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
      <div>
        <p>{e.message}</p>
        {e.fieldErrors.length > 0 && (
          <ul className="mt-1 list-disc pl-4">
            {e.fieldErrors.map((f, i) => (
              <li key={i}>
                {f.field ? `${f.field}: ` : ""}
                {f.message}
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
