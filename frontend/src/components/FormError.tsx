import { ApiError, type FieldError } from "../api/client";

/** Shows an error above a form's submit button, including per-field validation messages. */
export function FormError({ error }: { error: unknown }) {
  if (!error) return null;
  const message = error instanceof Error ? error.message : "Something went wrong.";
  const details = error instanceof ApiError && Array.isArray(error.details) ? (error.details as FieldError[]) : [];
  return (
    <div className="error" role="alert">
      {error instanceof ApiError && error.status === 429 ? "Too many attempts. Please wait a minute and try again." : message}
      {details.length > 0 && (
        <ul>
          {details.map((d, i) => (
            <li key={i}>
              {d.field ? `${d.field}: ` : ""}
              {d.message}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
