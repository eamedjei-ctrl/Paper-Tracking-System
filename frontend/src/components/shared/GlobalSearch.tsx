// Header search: a tracking number jumps straight to that document; anything else searches the list.
import { useState } from "react";
import { Search } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { findByTrackingNumber } from "@/api/documents";
import { Input } from "@/components/ui/input";

const TRACKING = /^[A-Z0-9]{2,10}-\d{4}-\d{1,}$/i;

export function GlobalSearch() {
  const [value, setValue] = useState("");
  const navigate = useNavigate();

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const text = value.trim();
    if (!text) return;
    if (TRACKING.test(text)) {
      try {
        const doc = await findByTrackingNumber(text.toUpperCase());
        setValue("");
        navigate(`/documents/${doc.id}`);
        return;
      } catch {
        toast("No document with that number — showing search results instead");
      }
    }
    navigate(`/documents?q=${encodeURIComponent(text)}`);
  };

  return (
    <form role="search" onSubmit={submit} className="relative hidden w-full max-w-xs sm:block">
      <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden="true" />
      <Input
        type="search"
        value={value}
        onChange={(e) => setValue(e.target.value)}
        placeholder="Tracking number or title"
        aria-label="Search documents by tracking number or title"
        className="h-9 pl-9"
      />
    </form>
  );
}
