import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { Link } from "react-router-dom";
import { useLogin } from "@/api/auth";
import { ApiErrorAlert } from "@/components/shared/ApiErrorAlert";
import { FormField } from "@/components/shared/FormField";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { AuthCard } from "./AuthCard";
import { loginSchema, type LoginForm } from "./schemas";
import { useRedirectAfterLogin } from "./useRedirectAfterLogin";

export default function LoginPage() {
  const login = useLogin();
  const goNext = useRedirectAfterLogin();
  const { register, handleSubmit, formState } = useForm<LoginForm>({ resolver: zodResolver(loginSchema) });
  const { errors } = formState;

  const onSubmit = handleSubmit((values) => login.mutate(values, { onSuccess: goNext }));

  return (
    <AuthCard
      title="Welcome back"
      description="Sign in to track your organization's documents."
      footer={<>New organization? <Link to="/signup" className="font-medium text-primary hover:underline">Start a free 14-day trial</Link></>}
    >
      <form noValidate onSubmit={onSubmit} className="grid gap-4">
        <FormField id="email" label="Email" error={errors.email?.message}>
          <Input type="email" autoComplete="email" autoFocus {...register("email")} />
        </FormField>
        <FormField id="password" label="Password" error={errors.password?.message}>
          <Input type="password" autoComplete="current-password" {...register("password")} />
        </FormField>
        <ApiErrorAlert error={login.error} />
        <Button type="submit" disabled={login.isPending} className="w-full">
          {login.isPending ? "Signing in…" : "Sign in"}
        </Button>
        <Link to="/forgot-password" className="text-center text-sm text-muted-foreground hover:text-foreground hover:underline">
          Forgot your password?
        </Link>
      </form>
    </AuthCard>
  );
}
