import { useRef, useState, type FormEvent } from "react";
import { toApiError } from "../api/errors";
import type { NewQuestion, PracticeArea } from "../api/types";
import { PRACTICE_AREAS } from "../utils/format";
import { checkLength, checkRequired, collectErrors } from "../utils/validation";
import { focusFirstError, SelectField, TextArea, TextField } from "./Field";
import { Alert, Button } from "./ui";

const EMPTY: NewQuestion = { area: "APTITUDE", topic: "", text: "", options: ["", "", "", ""], correct: 0, explanation: "" };

interface QuestionFormProps {
  initial?: NewQuestion;
  submitLabel: string;
  busy: boolean;
  error: Error | null;
  onSubmit: (question: NewQuestion, showErrors: (error: Error) => void) => void;
}

/** The fields of a multiple-choice question, for adding one and for changing it. */
export function QuestionForm({ initial = EMPTY, submitLabel, busy, error, onSubmit }: QuestionFormProps) {
  const form = useRef<HTMLFormElement>(null);
  const [values, setValues] = useState(initial);
  const [errors, setErrors] = useState<Record<string, string>>({});

  const bind = (name: "topic" | "text" | "explanation") => ({
    value: values[name],
    onChange: (event: { target: { value: string } }) => setValues({ ...values, [name]: event.target.value }),
    error: errors[name],
  });

  function checkOption(option: string, position: number) {
    const isRepeated = values.options.findIndex((other) => other.trim() === option.trim()) < position;
    return checkRequired(option, "Write this option.") ?? checkLength(option, 300) ?? (isRepeated ? "Every option must be different." : undefined);
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const found = collectErrors({
      topic: checkRequired(values.topic, "Enter a topic.") ?? checkLength(values.topic, 60),
      text: checkRequired(values.text, "Write the question.") ?? checkLength(values.text, 1000),
      ...Object.fromEntries(values.options.map((option, position) => [`option${position}`, checkOption(option, position)])),
      explanation: checkRequired(values.explanation, "Explain the right answer.") ?? checkLength(values.explanation, 1000),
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
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-1 xl:grid-cols-2">
        <SelectField label="Area" value={values.area} onChange={(event) => setValues({ ...values, area: event.target.value as PracticeArea })}>
          {Object.entries(PRACTICE_AREAS).map(([area, name]) => <option key={area} value={area}>{name}</option>)}
        </SelectField>
        <TextField label="Topic" {...bind("topic")} />
      </div>
      <TextArea label="Question" rows={3} {...bind("text")} />
      {values.options.map((option, position) => (
        <TextField
          key={position} label={`Option ${position + 1}`} value={option} error={errors[`option${position}`]}
          onChange={(event) =>
            setValues({ ...values, options: values.options.map((other, index) => (index === position ? event.target.value : other)) })
          }
        />
      ))}
      <SelectField
        label="Right answer" value={values.correct} hint="Users see the options in a random order."
        onChange={(event) => setValues({ ...values, correct: Number(event.target.value) })}
      >
        {values.options.map((option, position) => (
          <option key={position} value={position}>{`Option ${position + 1}${option.trim() && `: ${option}`}`}</option>
        ))}
      </SelectField>
      <TextArea label="Explanation" rows={3} {...bind("explanation")} hint="Shown after the test is submitted." />
      {error && <Alert tone="error">{error.message}</Alert>}
      <Button type="submit" busy={busy}>{submitLabel}</Button>
    </form>
  );
}
