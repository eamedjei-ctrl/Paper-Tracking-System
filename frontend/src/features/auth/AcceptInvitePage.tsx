// Works at both /invite/accept?token=... and /accept-invite?token=... (the backend emails the second).
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { useNavigate, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { useAcceptInvite } from "@/api/auth";
import { ApiErrorAlert } from "@/components/shared/ApiErrorAlert";
import { FormField } from "@/components/shared/FormField";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { AuthCard } from "./AuthCard";
import { acceptInviteSchema, type AcceptInviteForm } from "./schemas";

export default function AcceptInvitePage() {
  const [params] = useSearchParams();
  const token = params.get("token");
  const accept = useAcceptInvite();
  const navigate = useNavigate();
  const { register, handleSubmit, formState } = useForm<AcceptInviteForm>({ resolver: zodResolver(acceptInviteSchema) });
  const { errors } = formState;

  if (!token) {
    return (
      <AuthCard title="Invitation link missing">
        <p className="text-center text-sm">Open the full link from your invitation, or ask your admin to send a new one.</p>
      </AuthCard>
    );
  }

  const onSubmit = handleSubmit((v) =>
    accept.mutate(
      { token, full_name: v.full_name, password: v.password, phone: v.phone || null },
      {
        onSuccess: (me) => {
          toast.success(`Welcome to ${me.organization.name}!`);
          navigate("/dashboard", { replace: true });
        },
      },
    ),
  );

  return (
    <AuthCard title="Join your team" description="You've been invited to Paper Tracker. Set up your account.">
      <form noValidate onSubmit={onSubmit} className="grid gap-4">
        <FormField id="full_name" label="Full name" error={errors.full_name?.message}>
          <Input autoComplete="name" autoFocus {...register("full_name")} />
        </FormField>
        <FormField id="phone" label="Phone (optional)" hint="For SMS alerts later" error={errors.phone?.message}>
          <Input type="tel" autoComplete="tel" placeholder="024 000 0000" {...register("phone")} />
        </FormField>
        <FormField id="password" label="Password" hint="At least 8 characters" error={errors.password?.message}>
          <Input type="password" autoComplete="new-password" {...register("password")} />
        </FormField>
        <ApiErrorAlert error={accept.error} />
        <Button type="submit" disabled={accept.isPending} className="w-full">Accept invitation</Button>
      </form>
    </AuthCard>
  );
}
