// TanStack Query hooks for documents. Components call these; they never call axios themselves.
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { Attachment, Doc, DocumentCreate, Page } from "@/types";
import { api } from "./client";

/** Query-string filters for GET /documents (names match the backend's). */
export type DocumentParams = Record<string, string | number | boolean | string[] | undefined>;

export async function fetchDocuments(params: DocumentParams) {
  return (await api.get<Page<Doc>>("/documents", { params })).data;
}

export function useDocuments(params: DocumentParams) {
  return useQuery({
    queryKey: ["documents", params],
    queryFn: () => fetchDocuments(params),
    placeholderData: keepPreviousData, // keep the old page on screen while the next one loads
  });
}

/** Just the number of documents matching some filters (asks for 1 row and reads `total`). */
export function useDocumentCount(params: DocumentParams) {
  return useQuery({
    queryKey: ["documents", "count", params],
    queryFn: async () => (await fetchDocuments({ ...params, size: 1 })).total,
  });
}

/** Document types already used in this organization, as suggestions for the "Type" box. */
export function useDocumentTypes() {
  return useQuery({
    queryKey: ["documents", "types"],
    queryFn: async () => {
      const page = await fetchDocuments({ size: 100 });
      return [...new Set(page.items.map((d) => d.document_type).filter((t): t is string => !!t))].sort();
    },
    staleTime: 5 * 60_000,
  });
}

export function useCreateDocument() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (body: DocumentCreate) => (await api.post<Doc>("/documents", body)).data,
    onSuccess: () => {
      // Lists, counts and the dashboard are now out of date.
      queryClient.invalidateQueries({ queryKey: ["documents"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });
}

export function useUploadAttachment() {
  return useMutation({
    mutationFn: async ({ documentId, file }: { documentId: string; file: File }) => {
      const form = new FormData();
      form.append("file", file);
      return (await api.post<Attachment>(`/documents/${documentId}/attachments`, form)).data;
    },
  });
}

/** Look a document up by its tracking number (e.g. KIDO-2026-0001). */
export async function findByTrackingNumber(number: string) {
  return (await api.get<Doc>(`/documents/by-tracking/${encodeURIComponent(number)}`)).data;
}
