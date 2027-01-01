import { useLocation } from "react-router";
import { useConfirmEmail } from "../api/account";
import { toApiError } from "../api/errors";
import { useAuth } from "../auth/AuthContext";
import { AuthLayout } from "../components/AuthLayout";
import { Alert, Button, TextLink } from "../components/ui";

/**
 * Opened from an email. It waits for a click, because some mail programs open every link by themselves,
 * which would confirm an address that its owner never agreed to.
 */
export default function ConfirmEmailPage() {
  const token = useLocation().hash.slice(1);
  const { isLoggedIn } = useAuth();
  const confirm = useConfirmEmail();
  const isUseless = !token || (confirm.error && toApiError(confirm.error).code === "invalid_link");

  return (
    <AuthLayout title="Confirm your email address" intro="You need this before you can apply for a job.">
      {confirm.isSuccess ? (
        <Alert tone="success">
          Your email address is confirmed. {isLoggedIn ? <TextLink to="/dashboard">Go to the dashboard</TextLink> : <TextLink to="/login">Log in</TextLink>}
        </Alert>
      ) : isUseless ? (
        <Alert tone="error">
          This link has expired or is incomplete.{" "}
          {isLoggedIn ? <TextLink to="/profile">Ask for a new link in your profile</TextLink> : <><TextLink to="/login">Log in</TextLink> and ask for a new link in your profile.</>}
        </Alert>
      ) : (
        <>
          {confirm.error && <div className="mb-4"><Alert tone="error">{confirm.error.message}</Alert></div>}
          <Button busy={confirm.isPending} onClick={() => confirm.mutate(token)} className="w-full">
            Confirm my address
          </Button>
        </>
      )}
    </AuthLayout>
  );
}
