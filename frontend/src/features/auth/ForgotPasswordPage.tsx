import { zodResolver } from "@hookform/resolvers/zod";
import { MailCheck } from "lucide-react";
import { useForm } from "react-hook-form";
import { Link } from "react-router-dom";
import { useForgotPassword } from "@/api/auth";
import { ApiErrorAlert } from "@/components/shared/ApiErrorAlert";
import { FormField } from "@/components/shared/FormField";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { AuthCard } from "./AuthCard";
import { forgotSchema, type ForgotForm } from "./schemas";

export default function ForgotPasswordPage() {
  const forgot = useForgotPassword();
  const { register, handleSubmit, formState, getValues } = useForm<ForgotForm>({ resolver: zodResolver(forgotSchema) });

  return (
    <AuthCard
      title="Reset your password"
      description="We'll send a reset link to your email."
      footer={<Link to="/login" className="font-medium text-primary hover:underline">Back to sign in</Link>}
    >
      {forgot.isSuccess ? (
        <div role="status" className="flex gap-3 rounded-md bg-accent p-4 text-sm">
          <MailCheck className="size-5 shrink-0 text-primary" aria-hidden="true" />
          <div>
            If an account exists for <strong>{getValues("email")}</strong>, a reset link is on its way.
            <p className="mt-1 text-muted-foreground">While email isn't connected yet, the link is printed in the backend's console log.</p>
          </div>
        </div>
      ) : (
        <form noValidate onSubmit={handleSubmit((v) => forgot.mutate(v.email))} className="grid gap-4">
          <FormField id="email" label="Email" error={formState.errors.email?.message}>
            <Input type="email" autoComplete="email" autoFocus {...register("email")} />
          </FormField>
          <ApiErrorAlert error={forgot.error} />
          <Button type="submit" disabled={forgot.isPending} className="w-full">Send reset link</Button>
        </form>
      )}
    </AuthCard>
  );
}
