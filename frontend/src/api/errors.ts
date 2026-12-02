// Backend errors look like {"error": {"code", "message", "details"}}. ApiError wraps that.
import { AxiosError } from "axios";

export interface FieldError {
  field?: string;
  message: string;
}

export class ApiError extends Error {
  status: number;
  code?: string;
  details?: unknown;

  constructor(status: number, message: string, code?: string, details?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }

  /** Validation errors as a list of {field, message} (empty if there are none). */
  get fieldErrors(): FieldError[] {
    return Array.isArray(this.details) ? (this.details as FieldError[]) : [];
  }
}

/** Turn whatever axios threw into an ApiError with a human-friendly message. */
export function toApiError(err: unknown): ApiError {
  if (err instanceof ApiError) return err;
  if (err instanceof AxiosError) {
    if (!err.response) return new ApiError(0, "Can't reach the server. Check your internet connection (or that the backend is running).");
    const { status, data } = err.response;
    const e = (data as { error?: { code?: string; message?: string; details?: unknown } } | undefined)?.error;
    if (status === 429) return new ApiError(429, "Too many attempts. Please wait a minute and try again.", e?.code, e?.details);
    return new ApiError(status, e?.message || `Request failed (${status})`, e?.code, e?.details);
  }
  return new ApiError(0, err instanceof Error ? err.message : "Something went wrong.");
}
