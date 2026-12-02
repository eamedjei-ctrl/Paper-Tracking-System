import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { Link, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { useSignup } from "@/api/auth";
import { ApiErrorAlert } from "@/components/shared/ApiErrorAlert";
import { FormField } from "@/components/shared/FormField";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { AuthCard } from "./AuthCard";
import { cleanPrefix, signupSchema, type SignupForm } from "./schemas";

export default function SignupPage() {
  const signup = useSignup();
  const navigate = useNavigate();
  const { register, handleSubmit, formState, watch, setValue } = useForm<SignupForm>({
    resolver: zodResolver(signupSchema),
    defaultValues: { organization_name: "", tracking_prefix: "", full_name: "", email: "", password: "" },
  });
  const { errors } = formState;

  // Live preview of their first tracking number, e.g. KIDO-2026-0001.
  const prefix = watch("tracking_prefix");
  const preview = `${prefix || "KIDO"}-${new Date().getFullYear()}-0001`;
  const prefixField = register("tracking_prefix");

  const onSubmit = handleSubmit((values) =>
    signup.mutate(values, {
      onSuccess: () => {
        toast.success("Your organization is ready. Your 14-day trial has started.");
        navigate("/dashboard", { replace: true });
      },
    }),
  );

  return (
    <AuthCard
      title="Start your free trial"
      description="14 days free. Set up your organization in a minute."
      footer={<>Already have an account? <Link to="/login" className="font-medium text-primary hover:underline">Sign in</Link></>}
    >
      <form noValidate onSubmit={onSubmit} className="grid gap-4">
        <FormField id="organization_name" label="Organization name" error={errors.organization_name?.message}>
          <Input placeholder="e.g. KIDO Ltd" autoFocus {...register("organization_name")} />
        </FormField>

        <FormField
          id="tracking_prefix"
          label="Tracking prefix"
          error={errors.tracking_prefix?.message}
          hint={
            <>
              Letters and numbers. Can't be changed later. Your document numbers will look like{" "}
              <span className="rounded bg-muted px-1.5 py-0.5 font-mono font-semibold text-foreground" aria-live="polite">{preview}</span>
            </>
          }
        >
          <Input
            placeholder="KIDO"
            autoCapitalize="characters"
            className="font-mono uppercase"
            {...prefixField}
            onChange={(e) => setValue("tracking_prefix", cleanPrefix(e.target.value), { shouldValidate: formState.isSubmitted })}
          />
        </FormField>

        <div className="grid gap-4 sm:grid-cols-2">
          <FormField id="full_name" label="Your full name" error={errors.full_name?.message}>
            <Input autoComplete="name" {...register("full_name")} />
          </FormField>
          <FormField id="email" label="Work email" error={errors.email?.message}>
            <Input type="email" autoComplete="email" {...register("email")} />
          </FormField>
        </div>

        <FormField id="password" label="Password" hint="At least 8 characters" error={errors.password?.message}>
          <Input type="password" autoComplete="new-password" {...register("password")} />
        </FormField>

        <ApiErrorAlert error={signup.error} />
        <Button type="submit" disabled={signup.isPending} className="w-full">
          {signup.isPending ? "Creating your organization…" : "Create organization"}
        </Button>
      </form>
    </AuthCard>
  );
}
