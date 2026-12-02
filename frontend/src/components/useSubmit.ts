import { useState, type FormEvent } from "react";

/**
 * Handles the boring parts of a form submit: stop the page reload, disable the
 * button while waiting, and remember any error so <FormError> can show it.
 *
 *   const { onSubmit, busy, error } = useSubmit(async () => { ...call the API... });
 *   <form onSubmit={onSubmit}> ... <FormError error={error} /> <button disabled={busy}>
 */
export function useSubmit(action: () => Promise<void>) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await action();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };
  return { onSubmit, busy, error };
}
