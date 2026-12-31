import { useRef, useState, type FormEvent } from "react";
import { toApiError } from "../api/errors";
import type { NewJob } from "../api/types";
import { checkJobText, checkLength, checkRequired, collectErrors, MAX_JOB_CHARS } from "../utils/validation";
import { focusFirstError, TextArea, TextField } from "./Field";
import { Alert, Button } from "./ui";

const EMPTY: NewJob = { title: "", company: "", location: "", text: "" };

interface JobFormProps {
  initial?: NewJob;
  submitLabel: string;
  busy: boolean;
  error: Error | null;
  onSubmit: (job: NewJob, showErrors: (error: Error) => void) => void;
}

/** The fields of a job, for adding one and for changing it. */
export function JobForm({ initial = EMPTY, submitLabel, busy, error, onSubmit }: JobFormProps) {
  const form = useRef<HTMLFormElement>(null);
  const [values, setValues] = useState(initial);
  const [errors, setErrors] = useState<Record<string, string>>({});

  const bind = (name: keyof NewJob) => ({
    value: values[name],
    onChange: (event: { target: { value: string } }) => setValues({ ...values, [name]: event.target.value }),
    error: errors[name],
  });

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const found = collectErrors({
      title: checkRequired(values.title, "Enter a job title.") ?? checkLength(values.title, 200),
      company: checkLength(values.company, 150),
      location: checkLength(values.location, 150),
      text: checkJobText(values.text),
    });
    setErrors(found);
    if (Object.keys(found).length > 0) return focusFirstError(event.currentTarget);
    onSubmit(values, (problem) => {
      setErrors(toApiError(problem).fieldErrors);
      if (form.current) focusFirstError(form.current);
    });
  }

  return (
    <form ref={form} onSubmit={handleSubmit} noValidate className="space-y-4">
      <TextField label="Job title" {...bind("title")} />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-1 xl:grid-cols-2">
        <TextField label="Company (optional)" {...bind("company")} />
        <TextField label="Location (optional)" {...bind("location")} />
      </div>
      <TextArea
        label="Job description" rows={10} {...bind("text")}
        hint={`Paste the text itself, because links are not opened. ${values.text.length.toLocaleString("en")} of ${MAX_JOB_CHARS.toLocaleString("en")} characters.`}
      />
      {error && <Alert tone="error">{error.message}</Alert>}
      <Button type="submit" busy={busy}>
        {submitLabel}
      </Button>
    </form>
  );
}
