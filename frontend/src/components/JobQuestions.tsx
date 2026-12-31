import { Pencil, Plus, Trash2 } from "lucide-react";
import { useRef, useState, type FormEvent } from "react";
import { useDeleteJobQuestion, useJobQuestions, useSaveJobQuestion } from "../api/adminJobs";
import { toApiError } from "../api/errors";
import type { JobQuestion, NewJobQuestion } from "../api/types";
import { INTERVIEW_TYPES } from "../utils/format";
import { checkLength, checkRequired, collectErrors } from "../utils/validation";
import { ConfirmDialog } from "./ConfirmDialog";
import { focusFirstError, SelectField, TextArea, TextField } from "./Field";
import { useToast } from "./toast-context";
import { Alert, Badge, Button, Card, ErrorState, Loading } from "./ui";

const MAX_QUESTIONS = 20;
const MIN_POINTS = 2;
const MAX_POINTS = 5;
const EMPTY: NewJobQuestion = { kind: "TECHNICAL", topic: "", text: "", points: [] };

/** Administrators only: the questions that practice interviews for this job ask first. */
export function JobQuestions({ jobId }: { jobId: string }) {
  const questions = useJobQuestions(jobId);
  const save = useSaveJobQuestion(jobId);
  const remove = useDeleteJobQuestion(jobId);
  const showToast = useToast();
  const [editing, setEditing] = useState<string | null>(null); // The id of a question, or "new".
  const [deleting, setDeleting] = useState<JobQuestion | null>(null);

  function open(id: string | null) {
    save.reset();
    setEditing(id);
  }

  const form = (question?: JobQuestion) => (
    <JobQuestionForm
      key={question?.id ?? "new"} initial={question ?? EMPTY} submitLabel={question ? "Save question" : "Add question"}
      busy={save.isPending} error={save.error} onCancel={() => open(null)}
      onSubmit={(values, showErrors) =>
        save.mutate({ id: question?.id, question: values }, {
          onSuccess: () => {
            showToast(question ? "Question saved" : "Question added");
            setEditing(null);
          },
          onError: showErrors,
        })
      }
    />
  );

  const count = questions.data?.length ?? 0;
  return (
    <Card title="Your interview questions">
      <p className="max-w-[75ch] text-sm text-ink-2">
        Optional. Practice interviews for this job ask your questions first, and the AI writes the rest. If there are more
        than an interview has room for, each one gets a random choice. A mixed interview has room for about three technical
        questions for every two behavioural ones.
      </p>
      {questions.error && <div className="mt-4"><ErrorState error={questions.error} onRetry={() => void questions.refetch()} /></div>}
      {questions.isPending && <Loading />}
      {questions.data && (
        <>
          {count > 0 && (
            <ul className="mt-3 divide-y divide-line">
              {questions.data.map((question) => (
                <li key={question.id} className="py-4">
                  {editing === question.id ? form(question) : (
                    <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-3">
                      <div className="min-w-0 flex-1 basis-72">
                        <p className="mb-1.5 flex flex-wrap items-center gap-2 text-sm text-ink-2">
                          <Badge tone={question.kind === "TECHNICAL" ? "info" : "neutral"}>{INTERVIEW_TYPES[question.kind]}</Badge>
                          <span className="wrap-anywhere">{question.topic}</span>
                        </p>
                        <h3 className="font-semibold wrap-anywhere">{question.text}</h3>
                        {question.points.length > 0 && (
                          <ul className="mt-1.5 list-disc pl-5 text-sm wrap-anywhere text-ink-2">
                            {question.points.map((point) => <li key={point}>{point}</li>)}
                          </ul>
                        )}
                      </div>
                      <div className="flex gap-2.5">
                        <Button color="secondary" aria-label={`Edit: ${question.text}`} onClick={() => open(question.id)}>
                          <Pencil aria-hidden="true" />Edit
                        </Button>
                        <Button
                          color="dangerOutline" aria-label={`Delete: ${question.text}`}
                          onClick={() => {
                            remove.reset();
                            setDeleting(question);
                          }}
                        >
                          <Trash2 aria-hidden="true" />Delete
                        </Button>
                      </div>
                    </div>
                  )}
                </li>
              ))}
            </ul>
          )}
          <div className="mt-4">
            {editing === "new" ? form() : count < MAX_QUESTIONS ? (
              <Button color="secondary" onClick={() => open("new")}><Plus aria-hidden="true" />Add a question</Button>
            ) : (
              <p className="text-sm text-ink-2">This job has {MAX_QUESTIONS} questions, which is the most it can have.</p>
            )}
          </div>
        </>
      )}

      {deleting && (
        <ConfirmDialog
          title="Delete this question?" confirmLabel="Delete question" busy={remove.isPending} error={remove.error}
          onClose={() => setDeleting(null)}
          onConfirm={() =>
            remove.mutate(deleting.id, {
              onSuccess: () => {
                showToast("Question deleted");
                setDeleting(null);
              },
            })
          }
        >
          <p>New interviews will not ask it. Interviews that were already started keep it.</p>
        </ConfirmDialog>
      )}
    </Card>
  );
}

const splitLines = (text: string) => text.split("\n").map((line) => line.trim()).filter(Boolean);

function checkPoints(points: string[]) {
  if (points.length < MIN_POINTS || points.length > MAX_POINTS) return `Write ${MIN_POINTS} to ${MAX_POINTS} points, each on its own line.`;
  if (new Set(points).size < points.length) return "Every point must be different.";
  return points.map((point) => checkLength(point, 200)).find(Boolean);
}

function JobQuestionForm({ initial, submitLabel, busy, error, onSubmit, onCancel }: {
  initial: NewJobQuestion; submitLabel: string; busy: boolean; error: Error | null;
  onSubmit: (question: NewJobQuestion, showErrors: (error: Error) => void) => void; onCancel: () => void;
}) {
  const form = useRef<HTMLFormElement>(null);
  const [kind, setKind] = useState(initial.kind);
  const [topic, setTopic] = useState(initial.topic);
  const [text, setText] = useState(initial.text);
  const [lines, setLines] = useState(initial.points.join("\n"));
  const [errors, setErrors] = useState<Record<string, string>>({});
  const isTechnical = kind === "TECHNICAL";

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const points = isTechnical ? splitLines(lines) : [];
    const found = collectErrors({
      topic: checkRequired(topic, "Enter a topic.") ?? checkLength(topic, 60),
      text: checkRequired(text, "Write the question.") ?? checkLength(text, 500),
      points: isTechnical ? checkPoints(points) : undefined,
    });
    setErrors(found);
    if (Object.keys(found).length > 0) return focusFirstError(event.currentTarget);
    onSubmit({ kind, topic, text, points }, (problem) => {
      setErrors(toApiError(problem).fieldErrors);
      if (form.current) focusFirstError(form.current);
    });
  }

  return (
    <form ref={form} onSubmit={handleSubmit} noValidate className="max-w-3xl space-y-4">
      <div className="grid gap-4 sm:grid-cols-2">
        <SelectField label="Type of question" value={kind} onChange={(event) => setKind(event.target.value as NewJobQuestion["kind"])}>
          <option value="TECHNICAL">{INTERVIEW_TYPES.TECHNICAL}</option>
          <option value="BEHAVIORAL">{INTERVIEW_TYPES.BEHAVIORAL}</option>
        </SelectField>
        <TextField label="Topic" value={topic} error={errors.topic} hint="A word or two, such as Python." onChange={(event) => setTopic(event.target.value)} />
      </div>
      <TextArea label="Question" rows={2} value={text} error={errors.text} onChange={(event) => setText(event.target.value)} />
      {isTechnical ? (
        <TextArea
          label="What a good answer says" rows={4} value={lines} error={errors.points}
          hint={`${MIN_POINTS} to ${MAX_POINTS} short facts, each on its own line. Answers are scored against them, and people see them after answering.`}
          onChange={(event) => setLines(event.target.value)}
        />
      ) : (
        <p className="text-sm text-ink-2">Ask for a story, such as “Tell me about a time…”. Behavioural answers get feedback but no score.</p>
      )}
      {error && <Alert tone="error">{error.message}</Alert>}
      <div className="flex flex-wrap gap-2.5">
        <Button type="submit" busy={busy}>{submitLabel}</Button>
        <Button color="secondary" onClick={onCancel}>Cancel</Button>
      </div>
    </form>
  );
}
