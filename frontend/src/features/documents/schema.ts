// Rules for the "New document" form, matching the backend's DocumentCreate rules.
import { z } from "zod";
import { PRIORITIES } from "@/lib/documents";

export const newDocumentSchema = z.object({
  title: z.string().trim().min(2, "Give the document a title (at least 2 characters)").max(300, "Keep the title under 300 characters"),
  description: z.string().max(5000, "Keep the description under 5000 characters").optional(),
  document_type: z.string().trim().max(80, "Keep the type under 80 characters").optional(),
  priority: z.enum(PRIORITIES as [string, ...string[]]),
  due_date: z.string().optional(),
  department_id: z.string().optional(),
  is_confidential: z.boolean(),
});

export type NewDocumentForm = z.infer<typeof newDocumentSchema>;
