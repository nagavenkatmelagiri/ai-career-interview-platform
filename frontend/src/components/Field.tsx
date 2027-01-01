import { ChevronDown, CircleAlert } from "lucide-react";
import { useId, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from "react";

const CONTROL =
  "min-h-11.5 w-full rounded-control border border-control bg-surface px-3.5 py-2.5 text-base text-ink transition-colors placeholder:text-ink-3 hover:border-ink-2 aria-invalid:border-danger aria-invalid:ring-1 aria-invalid:ring-danger [&[readonly]]:bg-sunken";

interface Shared {
  label: string;
  error?: string;
  hint?: ReactNode;
}

/** The label, hint and error around a control. `render` receives what links them for screen readers. */
function FieldFrame({ label, error, hint, render }: Shared & {
  render: (links: { id: string; "aria-invalid": boolean; "aria-describedby": string | undefined }) => ReactNode;
}) {
  const id = useId();
  const describedBy = [error && `${id}-error`, hint && `${id}-hint`].filter(Boolean).join(" ");
  return (
    <div>
      <label htmlFor={id} className="mb-1.5 block text-sm font-semibold">
        {label}
      </label>
      {render({ id, "aria-invalid": Boolean(error), "aria-describedby": describedBy || undefined })}
      {hint && (
        <p id={`${id}-hint`} className="mt-1.5 text-[13px] text-ink-2">
          {hint}
        </p>
      )}
      <FieldError id={`${id}-error`} error={error} />
    </div>
  );
}

export function FieldError({ id, error }: { id: string; error?: string }) {
  if (!error) return null;
  return (
    <p className="mt-1.5 flex gap-1.5 text-[13px] font-medium text-danger">
      <CircleAlert aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
      <span id={id}>{error}</span>
    </p>
  );
}

export function TextField({ label, error, hint, ...rest }: Shared & InputHTMLAttributes<HTMLInputElement>) {
  return (
    <FieldFrame label={label} error={error} hint={hint} render={(links) => <input {...rest} {...links} className={CONTROL} />} />
  );
}

export function TextArea({ label, error, hint, ...rest }: Shared & TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return (
    <FieldFrame label={label} error={error} hint={hint} render={(links) => <textarea {...rest} {...links} className={CONTROL} />} />
  );
}

export function SelectField({ label, error, hint, ...rest }: Shared & SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <FieldFrame
      label={label} error={error} hint={hint}
      render={(links) => (
        <span className="relative block">
          <select {...rest} {...links} className={`${CONTROL} appearance-none truncate pr-10`} />
          <ChevronDown aria-hidden="true" className="pointer-events-none absolute top-1/2 right-3 size-4.5 -translate-y-1/2 text-ink-2" />
        </span>
      )}
    />
  );
}

/** A box that must be ticked. The label may hold links. */
export function CheckField({ label, error, ...rest }: { label: ReactNode; error?: string } & InputHTMLAttributes<HTMLInputElement>) {
  const id = useId();
  return (
    <div>
      <div className="flex gap-3">
        <input
          {...rest} id={id} type="checkbox" aria-invalid={Boolean(error)} aria-describedby={error && `${id}-error`}
          className="mt-0.5 size-5 shrink-0 accent-pine aria-invalid:outline-2 aria-invalid:outline-danger"
        />
        <label htmlFor={id} className="text-sm text-ink-2">{label}</label>
      </div>
      <FieldError id={`${id}-error`} error={error} />
    </div>
  );
}

/** After a failed submit, take the person to the first field that needs attention. */
export function focusFirstError(form: HTMLFormElement): void {
  // Wait until React has marked the fields.
  setTimeout(() => form.querySelector<HTMLElement>("[aria-invalid='true']")?.focus());
}
