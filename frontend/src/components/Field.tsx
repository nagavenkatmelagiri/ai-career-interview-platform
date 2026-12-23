import { useId, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from "react";

const CONTROL =
  "w-full rounded-lg border bg-white px-3 py-2.5 text-base text-slate-900 aria-invalid:border-red-600 border-slate-400 [&[readonly]]:bg-slate-100";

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
      <label htmlFor={id} className="mb-1.5 block text-sm font-medium text-slate-800">
        {label}
      </label>
      {render({ id, "aria-invalid": Boolean(error), "aria-describedby": describedBy || undefined })}
      {hint && (
        <p id={`${id}-hint`} className="mt-1 text-sm text-slate-600">
          {hint}
        </p>
      )}
      {error && (
        <p id={`${id}-error`} className="mt-1 text-sm font-medium text-red-700">
          {error}
        </p>
      )}
    </div>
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
    <FieldFrame label={label} error={error} hint={hint} render={(links) => <select {...rest} {...links} className={CONTROL} />} />
  );
}

/** After a failed submit, take the person to the first field that needs attention. */
export function focusFirstError(form: HTMLFormElement): void {
  // Wait until React has marked the fields.
  setTimeout(() => form.querySelector<HTMLElement>("[aria-invalid='true']")?.focus());
}
