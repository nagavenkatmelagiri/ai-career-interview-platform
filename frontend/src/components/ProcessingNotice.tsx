import { Check, LoaderCircle, RefreshCw } from "lucide-react";
import { useEffect, useState } from "react";
import type { Processing } from "../api/types";
import { Alert, Button, Card } from "./ui";

const SLOW_AFTER_MS = 30_000;

type What = "resume" | "job";

/** What the page needs to offer another try: a mutation from the api folder fits. */
interface Retry {
  mutate: () => void;
  isPending: boolean;
  error: Error | null;
}

/** The steps while a resume or job is being processed, or the reason if that failed. */
export function ProcessingNotice({ item, what, retry }: { item: Processing; what: What; retry?: Retry }) {
  if (item.status === "FAILED") {
    return (
      <div className="space-y-4">
        <Alert tone="error">{item.error?.message ?? `This ${what} could not be processed.`}</Alert>
        {retry?.error && <Alert tone="error">{retry.error.message}</Alert>}
        {retry && item.can_retry && (
          <Button busy={retry.isPending} onClick={() => retry.mutate()}>
            {!retry.isPending && <RefreshCw aria-hidden="true" />}
            Try again
          </Button>
        )}
      </div>
    );
  }
  return item.ready_to_match ? null : <Steps item={item} what={what} />;
}

/** The server reports no percentage, so this shows steps. Each try starts its own "longer than usual" timer. */
function Steps({ item, what }: { item: Processing; what: What }) {
  const [isSlow, setIsSlow] = useState(false);

  useEffect(() => {
    const timer = setTimeout(() => setIsSlow(true), SLOW_AFTER_MS);
    return () => clearTimeout(timer);
  }, []);

  const steps = [what === "resume" ? "Uploaded" : "Saved", `Reading the ${what}`, "Finding skills"];
  const current = item.status === "COMPLETED" ? 2 : 1;
  return (
    <Card>
      <div role="status">
        <ol className="grid gap-x-4 gap-y-3 sm:grid-cols-3">
          {steps.map((step, index) => (
            <li key={step} aria-current={index === current ? "step" : undefined} className={index > current ? "text-ink-3" : "font-semibold"}>
              <span aria-hidden="true" className="mb-2.5 block h-1.5 overflow-hidden rounded-full bg-track">
                {index < current && <span className="block h-full bg-pine" />}
                {index === current && <span className="block h-full w-1/2 animate-pulse rounded-full bg-pine" />}
              </span>
              <span className="flex items-center gap-2">
                {index < current && <Check aria-hidden="true" className="size-4.5 text-pine" />}
                {index === current && <LoaderCircle aria-hidden="true" className="size-4.5 animate-spin text-pine" />}
                {step}{index === current && "…"}
              </span>
            </li>
          ))}
        </ol>
      </div>
      <p className="mt-4 text-sm text-ink-2">
        {isSlow
          ? "This is taking longer than usual. The background worker may be busy or not running. You can leave this page; the work carries on."
          : "This page updates by itself when everything is ready. You can also leave it and come back."}
      </p>
    </Card>
  );
}
