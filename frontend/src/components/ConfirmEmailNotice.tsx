import { useResendConfirmation } from "../api/account";
import type { Profile } from "../api/types";
import { Alert, Button } from "./ui";

/** Shown until the person has opened the link in the email. */
export function ConfirmEmailNotice({ profile }: { profile: Profile }) {
  const resend = useResendConfirmation();
  if (profile.email_confirmed) return null;
  return (
    <Alert tone={resend.error ? "error" : "warning"}>
      <p>
        {resend.error?.message ?? (resend.isSuccess ? (
          <>We have sent the link again to <strong>{profile.email}</strong>. If it does not arrive, look in your spam folder.</>
        ) : (
          <>Confirm your email address before you apply for a job. We have sent a link to <strong>{profile.email}</strong>.</>
        ))}
      </p>
      {!resend.isSuccess && (
        <Button color="secondary" className="mt-3" busy={resend.isPending} onClick={() => resend.mutate()}>
          Send the link again
        </Button>
      )}
    </Alert>
  );
}
