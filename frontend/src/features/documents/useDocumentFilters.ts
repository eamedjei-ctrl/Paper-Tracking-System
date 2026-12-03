/*
 * The documents list keeps ALL its state (search, filters, sort, page) in the URL, e.g.
 *   /documents?q=letter&status=received&status=in_review&overdue=true&page=2
 * so the Back button, reloading and sharing a link all keep the same view.
 */
import { useSearchParams } from "react-router-dom";
import type { DocumentParams } from "@/api/documents";
import { PAGE_SIZES } from "@/lib/documents";

/** Yes/no filters the backend supports. */
export const FLAG_FILTERS = [
  { key: "overdue", label: "Overdue only" },
  { key: "held_by_me", label: "Held by me" },
  { key: "my_department", label: "My department" },
  { key: "pending_transfer", label: "Pending transfer" },
  { key: "is_confidential", label: "Confidential" },
  { key: "has_attachments", label: "Has attachments" },
] as const;

/** Filters with one value each. */
export const SINGLE_FILTERS = [
  "priority",
  "department_id",
  "holder_id",
  "document_type",
  "created_from",
  "created_to",
  "due_from",
  "due_to",
] as const;

export type SingleFilter = (typeof SINGLE_FILTERS)[number];
export type FlagFilter = (typeof FLAG_FILTERS)[number]["key"];

export function useDocumentFilters() {
  const [params, setParams] = useSearchParams();

  const q = params.get("q") ?? "";
  const statuses = params.getAll("status");
  const sort = params.get("sort") ?? "-created_at";
  const page = Math.max(1, Number(params.get("page")) || 1);
  const sizeParam = Number(params.get("size"));
  const size = (PAGE_SIZES as readonly number[]).includes(sizeParam) ? sizeParam : 25;
  const single = Object.fromEntries(SINGLE_FILTERS.map((k) => [k, params.get(k) ?? ""])) as Record<SingleFilter, string>;
  const flags = Object.fromEntries(FLAG_FILTERS.map((f) => [f.key, params.get(f.key) === "true"])) as Record<FlagFilter, boolean>;

  /** Change some URL values. Any change other than the page number goes back to page 1. */
  const update = (changes: Record<string, string | string[] | boolean | number | null>) => {
    const next = new URLSearchParams(params);
    for (const [key, value] of Object.entries(changes)) {
      next.delete(key);
      if (Array.isArray(value)) value.forEach((v) => next.append(key, v));
      else if (value === true) next.set(key, "true");
      else if (value !== null && value !== false && value !== "") next.set(key, String(value));
    }
    if (!("page" in changes)) next.delete("page");
    setParams(next, { replace: true });
  };

  const toggleStatus = (status: string) =>
    update({ status: statuses.includes(status) ? statuses.filter((s) => s !== status) : [...statuses, status] });

  /** Remove every filter and the search, keep sort and page size. */
  const clearAll = () => {
    const next = new URLSearchParams();
    if (params.get("sort")) next.set("sort", sort);
    if (params.get("size")) next.set("size", String(size));
    setParams(next, { replace: true });
  };

  /** The query string for GET /documents. */
  const apiParams: DocumentParams = { sort, page, size };
  if (q) apiParams.q = q;
  if (statuses.length) apiParams.status = statuses;
  for (const k of SINGLE_FILTERS) if (single[k]) apiParams[k] = single[k];
  for (const f of FLAG_FILTERS) if (flags[f.key]) apiParams[f.key] = true;

  const activeCount = statuses.length + SINGLE_FILTERS.filter((k) => single[k]).length + FLAG_FILTERS.filter((f) => flags[f.key]).length;

  return { q, statuses, sort, page, size, single, flags, update, toggleStatus, clearAll, apiParams, activeCount };
}

export type DocumentFilters = ReturnType<typeof useDocumentFilters>;
