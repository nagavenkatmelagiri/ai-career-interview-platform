import { useMutation } from "@tanstack/react-query";
import { useRef, useState, type FormEvent } from "react";
import { useLocation } from "react-router";
import { resetPassword } from "../api/account";
import { toApiError } from "../api/errors";
import { useAuth } from "../auth/AuthContext";
import { AuthLayout } from "../components/AuthLayout";
import { focusFirstError, TextField } from "../components/Field";
import { Alert, Button, TextLink } from "../components/ui";
import { checkNewPassword, collectErrors } from "../utils/validation";

/** Opened from an email. The part after the # proves that the person received it. */
export default function ResetPasswordPage() {
  const token = useLocation().hash.slice(1);
  const { isLoggedIn, logOut } = useAuth();
  const form = useRef<HTMLFormElement>(null);
  const [password, setPassword] = useState("");
  const [repeat, setRepeat] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const reset = useMutation({
    mutationFn: resetPassword,
    onSuccess: () => {
      if (isLoggedIn) logOut(); // The new password has ended that login.
    },
    onError: (error) => {
      setErrors(toApiError(error).fieldErrors);
      if (form.current) focusFirstError(form.current);
    },
  });
  const isUseless = !token || (reset.error && toApiError(reset.error).code === "invalid_link");

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const found = collectErrors({
      new_password: checkNewPassword(password),
      repeat: repeat === password ? undefined : "The two passwords are different.",
    });
    setErrors(found);
    if (Object.keys(found).length > 0) return focusFirstError(event.currentTarget);
    reset.mutate({ token, new_password: password });
  }

  return (
    <AuthLayout title="Choose a new password" intro="This logs you out everywhere else.">
      {reset.isSuccess ? (
        <Alert tone="success">
          Your new password is saved. <TextLink to="/login">Log in</TextLink>
        </Alert>
      ) : isUseless ? (
        <Alert tone="error">
          This link has expired, was already used or is incomplete. <TextLink to="/forgot-password">Ask for a new link</TextLink>
        </Alert>
      ) : (
        <form ref={form} onSubmit={handleSubmit} noValidate className="space-y-4">
          {reset.error && <Alert tone="error">{reset.error.message}</Alert>}
          <TextField
            label="New password" type="password" autoComplete="new-password" hint="At least 8 characters. Avoid common passwords and your own name."
            value={password} onChange={(event) => setPassword(event.target.value)} error={errors.new_password}
          />
          <TextField
            label="Repeat the new password" type="password" autoComplete="new-password"
            value={repeat} onChange={(event) => setRepeat(event.target.value)} error={errors.repeat}
          />
          <Button type="submit" busy={reset.isPending} className="w-full">
            Save the new password
          </Button>
        </form>
      )}
    </AuthLayout>
  );
}
