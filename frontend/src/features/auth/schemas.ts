// Form rules. They mirror the backend's rules (see SignupRequest etc. in openapi.json),
// so most mistakes are caught before anything is sent.
import { z } from "zod";

const email = z.string().trim().min(1, "Enter your email").email("Enter a valid email address");
const newPassword = z.string().min(8, "Use at least 8 characters").max(72, "Use at most 72 characters");
const fullName = z.string().trim().min(2, "Enter your full name").max(200);

export const loginSchema = z.object({
  email,
  password: z.string().min(1, "Enter your password"),
});

export const signupSchema = z.object({
  organization_name: z.string().trim().min(2, "Enter your organization's name").max(200),
  tracking_prefix: z
    .string()
    .regex(/^[A-Z0-9]{2,10}$/, "2–10 capital letters or digits, e.g. KIDO"),
  full_name: fullName,
  email,
  password: newPassword,
});

export const forgotSchema = z.object({ email });

export const resetSchema = z
  .object({ new_password: newPassword, confirm: z.string() })
  .refine((v) => v.new_password === v.confirm, { path: ["confirm"], message: "The passwords don't match" });

export const acceptInviteSchema = z.object({
  full_name: fullName,
  phone: z.string().trim().max(30).optional(),
  password: newPassword,
});

/** Make a tracking prefix valid while typing: capitals and digits only, max 10. */
export const cleanPrefix = (value: string) => value.toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, 10);

export type LoginForm = z.infer<typeof loginSchema>;
export type SignupForm = z.infer<typeof signupSchema>;
export type ForgotForm = z.infer<typeof forgotSchema>;
export type ResetForm = z.infer<typeof resetSchema>;
export type AcceptInviteForm = z.infer<typeof acceptInviteSchema>;
