// The filter controls. Shown in a side panel that slides in (on every screen size, so the list keeps its width).
import { useNames } from "@/api/lookups";
import { useDocumentTypes } from "@/api/documents";
import { Label } from "@/components/ui/label";
import { Checkbox, NativeSelect } from "@/components/ui/native";
import { Input } from "@/components/ui/input";
import { PRIORITIES, PRIORITY_LABEL, STATUSES, STATUS_LABEL } from "@/lib/documents";
import { FLAG_FILTERS, type DocumentFilters } from "./useDocumentFilters";

export function FilterPanel({ filters }: { filters: DocumentFilters }) {
  const { departments, people } = useNames();
  const { data: types = [] } = useDocumentTypes();
  const { single, flags, statuses, update, toggleStatus } = filters;

  const select = (key: keyof typeof single, label: string, options: { value: string; label: string }[]) => (
    <div className="grid gap-1.5">
      <Label htmlFor={`f-${key}`}>{label}</Label>
      <NativeSelect id={`f-${key}`} value={single[key]} onChange={(e) => update({ [key]: e.target.value })}>
        <option value="">Any</option>
        {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
      </NativeSelect>
    </div>
  );

  const dateRange = (fromKey: "created_from" | "due_from", toKey: "created_to" | "due_to", label: string) => (
    <fieldset className="grid gap-1.5">
      <legend className="mb-1.5 text-sm font-medium">{label}</legend>
      <div className="grid grid-cols-2 gap-2">
        <Input type="date" aria-label={`${label} from`} value={single[fromKey]} onChange={(e) => update({ [fromKey]: e.target.value })} />
        <Input type="date" aria-label={`${label} to`} value={single[toKey]} onChange={(e) => update({ [toKey]: e.target.value })} />
      </div>
    </fieldset>
  );

  return (
    <div className="grid gap-5">
      <fieldset>
        <legend className="mb-2 text-sm font-medium">Status</legend>
        <div className="grid grid-cols-2 gap-2">
          {STATUSES.map((s) => (
            <label key={s} className="flex items-center gap-2 text-sm">
              <Checkbox checked={statuses.includes(s)} onChange={() => toggleStatus(s)} />
              {STATUS_LABEL[s]}
            </label>
          ))}
        </div>
      </fieldset>

      {select("priority", "Priority", PRIORITIES.map((p) => ({ value: p, label: PRIORITY_LABEL[p] })))}
      {select("department_id", "Department", departments.map((d) => ({ value: d.id, label: d.name })))}
      {select("holder_id", "Holder", people.map((p) => ({ value: p.id, label: p.full_name })))}
      {select("document_type", "Document type", types.map((t) => ({ value: t, label: t })))}
      {dateRange("created_from", "created_to", "Created between")}
      {dateRange("due_from", "due_to", "Due between")}

      <fieldset>
        <legend className="mb-2 text-sm font-medium">Show only</legend>
        <div className="grid gap-2">
          {FLAG_FILTERS.map((f) => (
            <label key={f.key} className="flex items-center gap-2 text-sm">
              <Checkbox checked={flags[f.key]} onChange={(e) => update({ [f.key]: e.target.checked })} />
              {f.label}
            </label>
          ))}
        </div>
      </fieldset>
    </div>
  );
}
