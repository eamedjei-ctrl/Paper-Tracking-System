// Native <select>, <textarea> and checkbox styled like the shadcn inputs.
// Native controls are the most accessible and phone-friendly choice for simple forms.
import * as React from "react";
import { cn } from "@/lib/utils";

const fieldClass =
  "w-full rounded-md border border-input bg-background px-3 py-2 text-base ring-offset-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:opacity-50 aria-[invalid=true]:border-destructive md:text-sm";

export const NativeSelect = React.forwardRef<HTMLSelectElement, React.ComponentProps<"select">>(({ className, ...props }, ref) => (
  <select ref={ref} className={cn(fieldClass, "h-10", className)} {...props} />
));
NativeSelect.displayName = "NativeSelect";

export const Textarea = React.forwardRef<HTMLTextAreaElement, React.ComponentProps<"textarea">>(({ className, ...props }, ref) => (
  <textarea ref={ref} className={cn(fieldClass, "min-h-20", className)} {...props} />
));
Textarea.displayName = "Textarea";

export const Checkbox = React.forwardRef<HTMLInputElement, Omit<React.ComponentProps<"input">, "type">>(({ className, ...props }, ref) => (
  <input ref={ref} type="checkbox" className={cn("size-4 rounded border-input accent-[hsl(var(--primary))]", className)} {...props} />
));
Checkbox.displayName = "Checkbox";
