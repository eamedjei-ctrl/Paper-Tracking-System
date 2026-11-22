"use client";
import { useState } from "react";
import { Eye, EyeOff } from "lucide-react";
import { inputCls } from "./ui";
import { cn } from "@/lib/util";

export function PasswordInput({ id, value, onChange, autoComplete, invalid }: { id: string; value: string; onChange: (v: string) => void; autoComplete: string; invalid?: boolean }) {
  const [show, setShow] = useState(false);
  return (
    <div className="relative">
      <input id={id} type={show ? "text" : "password"} autoComplete={autoComplete} aria-invalid={invalid} value={value} onChange={(e) => onChange(e.target.value)} className={cn(inputCls, "h-11 pr-11")} />
      <button type="button" onClick={() => setShow((s) => !s)} aria-label={show ? "Hide password" : "Show password"} aria-pressed={show}
        className="absolute right-1.5 top-1/2 -translate-y-1/2 rounded-md p-1.5 text-ink-3 hover:bg-stone hover:text-ink">
        {show ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
      </button>
    </div>
  );
}
