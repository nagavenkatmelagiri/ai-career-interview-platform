import { useMutation } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { requestTokens } from "../api/account";
import { useAuth } from "../auth/AuthContext";
import { AuthLayout } from "../components/AuthLayout";
import { focusFirstError, TextField } from "../components/Field";
import { Alert, Button, TextLink } from "../components/ui";
import { checkEmail, checkRequired, collectErrors } from "../utils/validation";

export default function LoginPage() {
  const { logIn, hasExpired } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const login = useMutation({ mutationFn: requestTokens, onSuccess: logIn });

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const found = collectErrors({ email: checkEmail(email), password: checkRequired(password, "Enter your password.") });
    setErrors(found);
    if (Object.keys(found).length > 0) return focusFirstError(event.currentTarget);
    login.mutate({ email, password });
  }

  return (
    <AuthLayout title="Log in" intro="Compare your resume with real job posts.">
      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        {hasExpired && !login.error && <Alert tone="warning">Your session has ended. Please log in again.</Alert>}
        {login.error && <Alert tone="error">{login.error.message}</Alert>}
        <TextField
          label="Email" type="email" autoComplete="username"
          value={email} onChange={(event) => setEmail(event.target.value)} error={errors.email}
        />
        <TextField
          label="Password" type="password" autoComplete="current-password"
          value={password} onChange={(event) => setPassword(event.target.value)} error={errors.password}
        />
        <Button type="submit" busy={login.isPending} className="w-full">
          Log in
        </Button>
      </form>
      <p className="mt-6">
        <TextLink to="/forgot-password">Forgot your password?</TextLink>
      </p>
      <p className="mt-2 text-ink-2">
        New here? <TextLink to="/register">Create an account</TextLink>
      </p>
    </AuthLayout>
  );
}
