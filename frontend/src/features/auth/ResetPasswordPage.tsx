import { zodResolver } from "@hookform/resolvers/zod";
import { CheckCircle2 } from "lucide-react";
import { useForm } from "react-hook-form";
import { Link, useSearchParams } from "react-router-dom";
import { useResetPassword } from "@/api/auth";
import { ApiErrorAlert } from "@/components/shared/ApiErrorAlert";
import { FormField } from "@/components/shared/FormField";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { AuthCard } from "./AuthCard";
import { resetSchema, type ResetForm } from "./schemas";

export default function ResetPasswordPage() {
  const [params] = useSearchParams();
  const token = params.get("token"); // from the emailed link: /reset-password?token=...
  const reset = useResetPassword();
  const { register, handleSubmit, formState } = useForm<ResetForm>({ resolver: zodResolver(resetSchema) });
  const { errors } = formState;

  if (!token) {
    return (
      <AuthCard title="Link missing" footer={<Link to="/forgot-password" className="font-medium text-primary hover:underline">Request a new link</Link>}>
        <p className="text-center text-sm">Open the full link from your reset email.</p>
      </AuthCard>
    );
  }

  return (
    <AuthCard title="Choose a new password">
      {reset.isSuccess ? (
        <div role="status" className="grid justify-items-center gap-3 text-center text-sm">
          <CheckCircle2 className="size-10 text-primary" aria-hidden="true" />
          <p>Password changed. You can sign in with your new password now.</p>
          <Button asChild className="w-full"><Link to="/login">Sign in</Link></Button>
        </div>
      ) : (
        <form noValidate onSubmit={handleSubmit((v) => reset.mutate({ token, new_password: v.new_password }))} className="grid gap-4">
          <FormField id="new_password" label="New password" hint="At least 8 characters" error={errors.new_password?.message}>
            <Input type="password" autoComplete="new-password" autoFocus {...register("new_password")} />
          </FormField>
          <FormField id="confirm" label="Type it again" error={errors.confirm?.message}>
            <Input type="password" autoComplete="new-password" {...register("confirm")} />
          </FormField>
          <ApiErrorAlert error={reset.error} />
          <Button type="submit" disabled={reset.isPending} className="w-full">Save password</Button>
        </form>
      )}
    </AuthCard>
  );
}
