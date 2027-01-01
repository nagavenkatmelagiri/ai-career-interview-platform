import { useMutation } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { requestPasswordLink } from "../api/account";
import { AuthLayout } from "../components/AuthLayout";
import { focusFirstError, TextField } from "../components/Field";
import { Alert, Button, TextLink } from "../components/ui";
import { checkEmail, collectErrors } from "../utils/validation";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const request = useMutation({ mutationFn: requestPasswordLink });

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const found = collectErrors({ email: checkEmail(email) });
    setErrors(found);
    if (Object.keys(found).length > 0) return focusFirstError(event.currentTarget);
    request.mutate(email.trim());
  }

  return (
    <AuthLayout title="Forgot your password?" intro="We send you a link to choose a new one.">
      {request.isSuccess ? (
        <Alert tone="success">
          If <strong>{request.variables}</strong> has an account, an email with a link is on its way. The link works for one hour.
          Nothing there after five minutes? Check your spam folder, then ask again.
        </Alert>
      ) : (
        <form onSubmit={handleSubmit} noValidate className="space-y-4">
          {request.error && <Alert tone="error">{request.error.message}</Alert>}
          <TextField
            label="Email" type="email" autoComplete="username"
            value={email} onChange={(event) => setEmail(event.target.value)} error={errors.email}
          />
          <Button type="submit" busy={request.isPending} className="w-full">
            Send the link
          </Button>
        </form>
      )}
      <p className="mt-6 text-ink-2">
        <TextLink to="/login">Back to login</TextLink>
      </p>
    </AuthLayout>
  );
}
