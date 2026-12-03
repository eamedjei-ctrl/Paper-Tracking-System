// Download the current list (all pages, current filters) as a CSV file that opens in Excel.
import { fetchDocuments, type DocumentParams } from "@/api/documents";
import { STATUS_LABEL } from "@/lib/documents";
import { formatDate, formatDateTime } from "@/lib/format";
import type { Doc } from "@/types";

const cell = (v: unknown) => `"${String(v ?? "").replace(/"/g, '""')}"`;

export async function exportDocumentsCsv(params: DocumentParams, names: { person: (id: string | null) => string; dept: (id: string | null) => string }) {
  // The backend has no export endpoint yet, so fetch every page (100 at a time).
  const rows: Doc[] = [];
  for (let page = 1; ; page++) {
    const data = await fetchDocuments({ ...params, page, size: 100 });
    rows.push(...data.items);
    if (rows.length >= data.total || data.items.length === 0) break;
  }
  const header = ["Tracking number", "Title", "Status", "Priority", "Type", "Holder", "Department", "Due date", "Overdue", "Confidential", "Created", "Last updated"];
  const lines = rows.map((d) =>
    [
      d.tracking_number,
      d.title,
      STATUS_LABEL[d.status],
      d.priority,
      d.document_type,
      names.person(d.current_holder_id),
      names.dept(d.current_department_id),
      d.due_date ? formatDate(d.due_date) : "",
      d.is_overdue ? "Yes" : "No",
      d.is_confidential ? "Yes" : "No",
      formatDateTime(d.created_at),
      formatDateTime(d.updated_at),
    ].map(cell).join(","),
  );
  const csv = "﻿" + [header.map(cell).join(","), ...lines].join("\r\n"); // BOM so Excel reads UTF-8
  const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
  const a = Object.assign(document.createElement("a"), { href: url, download: `documents-${new Date().toISOString().slice(0, 10)}.csv` });
  a.click();
  URL.revokeObjectURL(url);
  return rows.length;
}
