/*
 * Register a new paper document. After saving, shows the new tracking number in big letters
 * with buttons to print its QR label, transfer it, or create another.
 */
import { useRef, useState } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { Check, Copy, FilePlus2, Paperclip, Printer, Send, X } from "lucide-react";
import { useForm } from "react-hook-form";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { api } from "@/api/client";
import { useCreateDocument, useDocumentTypes, useUploadAttachment } from "@/api/documents";
import { toApiError } from "@/api/errors";
import { useDepartments } from "@/api/lookups";
import { ApiErrorAlert } from "@/components/shared/ApiErrorAlert";
import { FormField } from "@/components/shared/FormField";
import { PageHeader } from "@/components/shared/PageHeader";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Checkbox, NativeSelect, Textarea } from "@/components/ui/native";
import { PRIORITIES, PRIORITY_LABEL } from "@/lib/documents";
import { useAuthStore } from "@/stores/auth";
import type { Doc, Priority } from "@/types";
import { newDocumentSchema, type NewDocumentForm } from "./schema";

export default function NewDocumentPage() {
  const user = useAuthStore((s) => s.user);
  const [created, setCreated] = useState<{ doc: Doc; failedUploads: string[] } | null>(null);

  if (created) return <CreatedScreen doc={created.doc} failedUploads={created.failedUploads} onAnother={() => setCreated(null)} />;
  return <NewDocumentFormView defaultDepartment={user?.department_id ?? ""} onCreated={(doc, failedUploads) => setCreated({ doc, failedUploads })} />;
}

function NewDocumentFormView({ defaultDepartment, onCreated }: { defaultDepartment: string; onCreated: (doc: Doc, failed: string[]) => void }) {
  const create = useCreateDocument();
  const upload = useUploadAttachment();
  const { data: departments = [] } = useDepartments();
  const { data: types = [] } = useDocumentTypes();
  const [files, setFiles] = useState<File[]>([]);
  const [dragging, setDragging] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);

  const { register, handleSubmit, formState } = useForm<NewDocumentForm>({
    resolver: zodResolver(newDocumentSchema),
    defaultValues: { title: "", description: "", document_type: "", priority: "normal", due_date: "", department_id: defaultDepartment, is_confidential: false },
  });
  const { errors } = formState;

  const addFiles = (list: FileList | null) => list && setFiles((f) => [...f, ...Array.from(list)]);

  const onSubmit = handleSubmit((v) =>
    create.mutate(
      {
        title: v.title.trim(),
        description: v.description?.trim() || null,
        document_type: v.document_type?.trim() || null,
        priority: v.priority as Priority,
        due_date: v.due_date || null,
        department_id: v.department_id || null,
        is_confidential: v.is_confidential,
      },
      {
        onSuccess: async (doc) => {
          // Upload attachments one by one after the document exists.
          const failed: string[] = [];
          for (const file of files) {
            try {
              await upload.mutateAsync({ documentId: doc.id, file });
            } catch (e) {
              failed.push(`${file.name}: ${toApiError(e).message}`);
            }
          }
          toast.success(`Registered ${doc.tracking_number}`);
          onCreated(doc, failed);
        },
      },
    ),
  );

  const busy = create.isPending || upload.isPending;

  return (
    <>
      <PageHeader title="New document" description="Register a paper document to get its tracking number." />
      <Card className="max-w-2xl">
        <CardContent className="p-6">
          <form noValidate onSubmit={onSubmit} className="grid gap-5">
            <FormField id="title" label="Title" error={errors.title?.message}>
              <Input autoFocus placeholder="e.g. Request for transcript – Kofi Mensah" {...register("title")} />
            </FormField>
            <FormField id="description" label="Description (optional)" error={errors.description?.message}>
              <Textarea rows={3} {...register("description")} />
            </FormField>

            <div className="grid gap-5 sm:grid-cols-2">
              <FormField id="document_type" label="Document type (optional)" hint="e.g. Letter, Memo, Invoice" error={errors.document_type?.message}>
                <Input list="document-types" {...register("document_type")} />
              </FormField>
              <datalist id="document-types">{types.map((t) => <option key={t} value={t} />)}</datalist>
              <FormField id="priority" label="Priority" error={errors.priority?.message}>
                <NativeSelect {...register("priority")}>
                  {PRIORITIES.map((p) => <option key={p} value={p}>{PRIORITY_LABEL[p]}</option>)}
                </NativeSelect>
              </FormField>
              <FormField id="due_date" label="Due date (optional)" error={errors.due_date?.message}>
                <Input type="date" {...register("due_date")} />
              </FormField>
              <FormField id="department_id" label="Department (optional)" error={errors.department_id?.message}>
                <NativeSelect {...register("department_id")}>
                  <option value="">No department</option>
                  {departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
                </NativeSelect>
              </FormField>
            </div>

            <label className="flex items-start gap-3 rounded-md border p-3 text-sm">
              <Checkbox className="mt-0.5" {...register("is_confidential")} />
              <span>
                <span className="font-medium">Confidential</span>
                <span className="block text-muted-foreground">Only the holder, the creator, the department head and admins can see it. Everyone else gets "not found".</span>
              </span>
            </label>

            {/* Attachments: drag and drop, or click to choose. Uploaded after the document is created. */}
            <div>
              <p className="mb-1.5 text-sm font-medium">Attachments (optional)</p>
              <div
                role="button"
                tabIndex={0}
                onClick={() => fileInput.current?.click()}
                onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && fileInput.current?.click()}
                onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
                onDragLeave={() => setDragging(false)}
                onDrop={(e) => { e.preventDefault(); setDragging(false); addFiles(e.dataTransfer.files); }}
                className={`grid cursor-pointer justify-items-center gap-1 rounded-md border-2 border-dashed p-6 text-center text-sm text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring ${dragging ? "border-primary bg-accent" : ""}`}
              >
                <Paperclip className="size-5" aria-hidden="true" />
                Drop scans or photos here, or click to choose files
              </div>
              <input ref={fileInput} type="file" multiple className="sr-only" aria-label="Choose attachment files" onChange={(e) => { addFiles(e.target.files); e.target.value = ""; }} />
              {files.length > 0 && (
                <ul className="mt-2 grid gap-1 text-sm">
                  {files.map((f, i) => (
                    <li key={i} className="flex items-center gap-2">
                      <Paperclip className="size-3" aria-hidden="true" />
                      <span className="truncate">{f.name}</span>
                      <span className="text-xs text-muted-foreground">{Math.ceil(f.size / 1024)} KB</span>
                      <button type="button" className="ml-auto rounded p-1 hover:bg-accent" aria-label={`Remove ${f.name}`} onClick={() => setFiles(files.filter((_, j) => j !== i))}>
                        <X className="size-3" />
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <ApiErrorAlert error={create.error && toApiError(create.error).status !== 402 ? create.error : null} />
            <div className="flex gap-2">
              <Button type="submit" disabled={busy}><FilePlus2 /> {busy ? "Saving…" : "Register document"}</Button>
              <Button type="button" variant="outline" asChild><Link to="/documents">Cancel</Link></Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </>
  );
}

function CreatedScreen({ doc, failedUploads, onAnother }: { doc: Doc; failedUploads: string[]; onAnother: () => void }) {
  const [copied, setCopied] = useState(false);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(doc.tracking_number);
      setCopied(true);
      toast("Tracking number copied");
    } catch {
      toast.error("Couldn't copy — select the number and copy it yourself");
    }
  };

  // The label PDF needs the sign-in token, so download it through the API client and open it.
  const printLabel = async () => {
    try {
      const res = await api.get<Blob>(`/documents/${doc.id}/qr/label.pdf`, { responseType: "blob" });
      window.open(URL.createObjectURL(res.data), "_blank");
    } catch (e) {
      toast.error(toApiError(e).message);
    }
  };

  return (
    <div className="mx-auto grid max-w-xl justify-items-center gap-6 py-6 text-center">
      <div className="grid size-14 place-items-center rounded-full bg-status-approved/15 text-status-approved">
        <Check className="size-7" aria-hidden="true" />
      </div>
      <div>
        <h1 className="text-2xl font-bold">Document registered</h1>
        <p className="mt-1 text-muted-foreground">{doc.title}</p>
      </div>
      <div className="grid w-full gap-2 rounded-xl border-2 border-dashed border-primary/40 bg-card p-6">
        <p className="text-sm text-muted-foreground">Tracking number — write it on the paper</p>
        <p className="break-all font-mono text-3xl font-bold tracking-wide sm:text-4xl" data-testid="tracking-number">{doc.tracking_number}</p>
        <Button variant="outline" size="sm" className="mx-auto" onClick={copy}>
          {copied ? <Check /> : <Copy />} {copied ? "Copied" : "Copy number"}
        </Button>
      </div>
      {failedUploads.length > 0 && (
        <div role="alert" className="w-full rounded-md border border-destructive/30 bg-destructive/10 p-3 text-left text-sm text-destructive">
          Some attachments didn't upload: <ul className="list-disc pl-4">{failedUploads.map((f) => <li key={f}>{f}</li>)}</ul>
        </div>
      )}
      <div className="grid w-full gap-2 sm:grid-cols-2">
        <Button onClick={printLabel}><Printer /> Print QR label</Button>
        <Button asChild variant="secondary"><Link to={`/documents/${doc.id}?action=transfer`}><Send /> Transfer now</Link></Button>
        <Button variant="outline" onClick={onAnother}><FilePlus2 /> Create another</Button>
        <Button asChild variant="outline"><Link to={`/documents/${doc.id}`}>Go to document</Link></Button>
      </div>
    </div>
  );
}
