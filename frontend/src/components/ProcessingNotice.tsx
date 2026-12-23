import { useEffect, useState } from "react";
import type { Processing } from "../api/types";
import { Alert, Loading } from "./ui";

const SLOW_AFTER_MS = 30_000;

/** What to show while a resume or job is being processed, or if that failed. */
export function ProcessingNotice({ item, what }: { item: Processing; what: string }) {
  const [isSlow, setIsSlow] = useState(false);

  useEffect(() => {
    const timer = setTimeout(() => setIsSlow(true), SLOW_AFTER_MS);
    return () => clearTimeout(timer);
  }, []);

  if (item.status === "FAILED") {
    return <Alert tone="error">{item.error?.message ?? `This ${what} could not be processed.`}</Alert>;
  }
  if (item.ready_to_match) return null;
  return (
    <div className="rounded-xl border border-slate-200 bg-white px-5">
      <Loading label={item.status === "COMPLETED" ? "Finding skills" : `Reading the ${what}`} />
      {isSlow && (
        <p className="pb-5 text-sm text-slate-600">
          This is taking longer than usual. The background worker may be busy or not running. You can leave this page; the
          work carries on.
        </p>
      )}
    </div>
  );
}
