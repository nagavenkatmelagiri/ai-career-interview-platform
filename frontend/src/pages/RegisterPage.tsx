import { useMutation } from "@tanstack/react-query";
import { useRef, useState, type FormEvent } from "react";
import { registerAccount, requestTokens, type Registration } from "../api/account";
import { toApiError } from "../api/errors";
import { useAuth } from "../auth/AuthContext";
import { AuthLayout } from "../components/AuthLayout";
import { CheckField, focusFirstError, TextField } from "../components/Field";
import { Alert, Button, TextLink } from "../components/ui";
import { checkEmail, checkLength, checkNewPassword, collectErrors } from "../utils/validation";

const EMPTY = { first_name: "", last_name: "", email: "", password: "" };

export default function RegisterPage() {
  const { logIn } = useAuth();
  const form = useRef<HTMLFormElement>(null);
  const [values, setValues] = useState(EMPTY);
  const [hasAgreed, setHasAgreed] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const register = useMutation({
    mutationFn: async (details: Registration) => {
      await registerAccount(details);
      return requestTokens(details);
    },
    onSuccess: logIn,
    onError: (error) => {
      setErrors(toApiError(error).fieldErrors);
      if (form.current) focusFirstError(form.current);
    },
  });

  // One function for every field: `name` says which one changed.
  const bind = (name: keyof typeof EMPTY) => ({
    value: values[name],
    onChange: (event: { target: { value: string } }) => setValues({ ...values, [name]: event.target.value }),
    error: errors[name],
  });

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const found = collectErrors({
      first_name: checkLength(values.first_name, 150),
      last_name: checkLength(values.last_name, 150),
      email: checkEmail(values.email),
      password: checkNewPassword(values.password),
      agreed: hasAgreed ? undefined : "Please tick this box to create an account.",
    });
    setErrors(found);
    if (Object.keys(found).length > 0) return focusFirstError(event.currentTarget);
    register.mutate(values);
  }

  return (
    <AuthLayout title="Create an account" intro="Your resume and results are visible only to you, until you apply for a job.">
      <form ref={form} onSubmit={handleSubmit} noValidate className="space-y-4">
        {register.error && <Alert tone="error">{register.error.message}</Alert>}
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField label="First name (optional)" autoComplete="given-name" {...bind("first_name")} />
          <TextField label="Last name (optional)" autoComplete="family-name" {...bind("last_name")} />
        </div>
        <TextField label="Email" type="email" autoComplete="username" {...bind("email")} />
        <TextField
          label="Password" type="password" autoComplete="new-password"
          hint="At least 8 characters. Avoid common passwords and your own name." {...bind("password")}
        />
        <CheckField
          checked={hasAgreed} onChange={(event) => setHasAgreed(event.target.checked)} error={errors.agreed}
          label={
            <>
              I am 18 or older. I agree to the <TextLink to="/terms" newTab>terms of use</TextLink> and to the use of my data as the{" "}
              <TextLink to="/privacy" newTab>privacy page</TextLink> describes.
            </>
          }
        />
        <Button type="submit" busy={register.isPending} className="w-full">
          Create account
        </Button>
      </form>
      <p className="mt-6 text-ink-2">
        Already have an account? <TextLink to="/login">Log in</TextLink>
      </p>
    </AuthLayout>
  );
}
