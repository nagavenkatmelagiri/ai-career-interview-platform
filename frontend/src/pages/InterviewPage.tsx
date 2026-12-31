import { ArrowRight, Circle, CircleAlert, CircleCheck, CircleDot, LoaderCircle, Lock, RefreshCw } from "lucide-react";
import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import { Navigate, useNavigate, useParams } from "react-router";
import { useInterview, useInterviewAction } from "../api/interviews";
import type { Interview, InterviewQuestion } from "../api/types";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { DeleteInterview } from "../components/DeleteInterview";
import { FieldError, focusFirstError } from "../components/Field";
import { QuestionFeedback } from "../components/QuestionFeedback";
import { Alert, Badge, Button, ButtonLink, Card, ErrorState, Loading, PageTitle } from "../components/ui";
import { Workspace } from "../components/Workspace";
import { readDraft, saveDraft } from "../utils/drafts";
import { interviewProblem, INTERVIEW_TYPES, plural } from "../utils/format";
import { checkAnswer, MAX_ANSWER_CHARS } from "../utils/validation";

export default function InterviewPage() {
  const { interviewId = "" } = useParams();
  const interview = useInterview(interviewId);
  const action = useInterviewAction(interviewId);
  const { data } = interview;

  if (!data) {
    return (
      <Workspace title="Interview">
        {interview.error ? <ErrorState error={interview.error} onRetry={() => void interview.refetch()} /> : <Loading />}
      </Workspace>
    );
  }
  if (data.status === "PREPARING" || data.status === "FAILED") {
    const title = data.status === "FAILED" ? "Your interview could not start" : "Getting your interview ready";
    return (
      <Workspace {...titlesOf(data)} actions={<DeleteInterview id={data.id} />}>
        <div className="mx-auto max-w-2xl">
          <PageTitle>{title}</PageTitle>
          <h1 className="mb-5 font-display text-[26px] leading-tight font-bold tracking-[-0.025em] sm:text-3xl">{title}</h1>
          {data.status === "PREPARING" ? (
            <Card>
              <Loading label="Writing your questions" />
              <p className="text-sm text-ink-2">
                An AI model reads your projects and the job, then writes {plural(data.question_count, "question")}. This page
                continues by itself when they are ready.
              </p>
            </Card>
          ) : (
            <div className="space-y-4">
              <Alert tone="error">{interviewProblem(data.error, "The questions could not be written.")}</Alert>
              {action.error && <Alert tone="error">{action.error.message}</Alert>}
              <Button busy={action.isPending} onClick={() => action.mutate({ type: "retryQuestions" })}>
                {!action.isPending && <RefreshCw aria-hidden="true" />}
                Try again
              </Button>
            </div>
          )}
        </div>
      </Workspace>
    );
  }
  return <Questions interview={data} />;
}

const titlesOf = (interview: Interview) => ({
  title: `${INTERVIEW_TYPES[interview.interview_type]} interview`,
  detail: [interview.job_title, interview.company].filter(Boolean).join(", "),
});

function Questions({ interview }: { interview: Interview }) {
  const action = useInterviewAction(interview.id);
  const finish = useInterviewAction(interview.id);
  const navigate = useNavigate();
  const [isFinishing, setIsFinishing] = useState(false);
  // After answering, stay on that question to show its feedback. Otherwise show the next open one.
  const [answered, setAnswered] = useState<number | null>(null);

  const isComplete = interview.status === "COMPLETED";
  const question =
    interview.questions.find((item) => item.number === answered) ?? interview.questions.find((item) => item.status === "OPEN");
  const number = question?.number;

  // The button that was pressed is gone, so take keyboard and screen reader users to the new question.
  const heading = useRef<HTMLHeadingElement>(null);
  const lastNumber = useRef(number);
  useEffect(() => {
    if (lastNumber.current === number) return;
    lastNumber.current = number;
    heading.current?.focus();
  }, [number]);

  const reportPath = `/interviews/${interview.id}/report`;
  if (!question) return <Navigate to={reportPath} replace />;

  const left = interview.question_count - interview.answered_count;
  const progress = `Question ${question.number} of ${interview.question_count}`;
  return (
    <Workspace
      {...titlesOf(interview)}
      progress={{ text: progress, done: interview.answered_count, total: interview.question_count }}
      actions={
        <>
          {!isComplete && <Button color="secondary" onClick={() => setIsFinishing(true)}>Finish early</Button>}
          <DeleteInterview id={interview.id} />
        </>
      }
    >
      <PageTitle>{progress}</PageTitle>
      <div className="grid items-start gap-x-9 gap-y-8 lg:grid-cols-[230px_minmax(0,1fr)] xl:grid-cols-[230px_minmax(0,1fr)_270px]">
        <QuestionList interview={interview} current={question.number} />
        <div className="min-w-0">
          <div className="mb-3.5 flex flex-wrap gap-2">
            <Badge tone="info">{question.kind === "technical" ? "Technical" : "Behavioural, not scored"}</Badge>
            <Badge>{question.topic}</Badge>
          </div>
          <h1 ref={heading} tabIndex={-1} className="mb-6 font-display text-[clamp(22px,2.4vw,32px)] leading-tight font-semibold tracking-[-0.02em] text-pretty wrap-anywhere outline-none">
            {question.question}
          </h1>
          {question.status === "OPEN" ? (
            <AnswerForm
              key={question.number}
              interviewId={interview.id}
              question={question}
              busy={action.isPending}
              error={action.error}
              onSubmit={(answer) =>
                action.mutate(
                  { type: "answer", number: question.number, answer },
                  {
                    onSuccess: () => {
                      saveDraft(interview.id, question.number, "");
                      setAnswered(question.number);
                    },
                  },
                )
              }
            />
          ) : (
            <div className="space-y-5">
              <Card>
                <QuestionFeedback
                  question={question}
                  isRetrying={action.isPending}
                  onRetry={() => action.mutate({ type: "retryCheck", number: question.number })}
                />
              </Card>
              {action.error && <Alert tone="error">{action.error.message}</Alert>}
              {isComplete ? (
                <ButtonLink to={reportPath}>See the report<ArrowRight aria-hidden="true" /></ButtonLink>
              ) : (
                <Button onClick={() => setAnswered(null)}>Next question<ArrowRight aria-hidden="true" /></Button>
              )}
            </div>
          )}
        </div>
        <HowItIsChecked kind={question.kind} />
      </div>

      {isFinishing && (
        <ConfirmDialog
          title="Finish this interview now?" confirmLabel="Finish interview" busy={finish.isPending} error={finish.error}
          onClose={() => setIsFinishing(false)}
          onConfirm={() => finish.mutate({ type: "finish" }, { onSuccess: () => navigate(reportPath) })}
        >
          <p>
            Questions without an answer: {left}. Technical ones count as missed in the score, and you cannot answer them
            later.
          </p>
        </ConfirmDialog>
      )}
    </Workspace>
  );
}

/** Where the person is. The topic of a question stays hidden until it is asked. */
function QuestionList({ interview, current }: { interview: Interview; current: number }) {
  const numbers = Array.from({ length: interview.question_count }, (_, index) => index + 1);
  return (
    <aside aria-label="Questions" className="hidden lg:block">
      <h2 className="mb-3 px-3 font-display text-base font-semibold">{plural(interview.question_count, "question")}</h2>
      <ol className="space-y-0.5">
        {numbers.map((number) => {
          const question = interview.questions.find((item) => item.number === number);
          const isCurrent = number === current;
          const isKnown = question !== undefined && (isCurrent || question.status !== "OPEN");
          return (
            <li key={number} aria-current={isCurrent ? "step" : undefined} className={`flex gap-2.75 rounded-xl p-3 ${isCurrent ? "bg-mist" : ""}`}>
              <QuestionIcon question={isKnown ? question : undefined} />
              <span className="min-w-0 wrap-anywhere">
                <span className={`block text-sm ${isCurrent ? "font-semibold" : "font-medium"}`}>{isKnown ? question.topic : `Question ${number}`}</span>
                <span className="block text-[13px] text-ink-2">{isKnown ? stateOf(question) : "Not asked yet"}</span>
              </span>
            </li>
          );
        })}
      </ol>
    </aside>
  );
}

function QuestionIcon({ question }: { question?: InterviewQuestion }) {
  const size = "mt-px size-4.5 shrink-0";
  if (!question) return <Circle aria-hidden="true" className={`${size} text-control`} />;
  switch (question.status) {
    case "OPEN":
      return <CircleDot aria-hidden="true" className={`${size} text-pine`} />;
    case "CHECKING":
      return <LoaderCircle aria-hidden="true" className={`${size} animate-spin text-pine`} />;
    case "FAILED":
      return <CircleAlert aria-hidden="true" className={`${size} text-danger`} />;
    default:
      return <CircleCheck aria-hidden="true" className={`${size} text-pine`} />;
  }
}

function stateOf({ kind, status, points }: InterviewQuestion): string {
  const name = kind === "technical" ? "Technical" : "Behavioural";
  if (status === "CHECKING") return `${name}, being checked`;
  if (status === "FAILED") return `${name}, not checked`;
  if (points) return `${name}, ${points.filter((point) => point.covered).length} of ${points.length} points`;
  return name;
}

function HowItIsChecked({ kind }: { kind: InterviewQuestion["kind"] }) {
  const facts = kind === "technical"
    ? ["Your answer is compared with a few expected points.", "Each covered point shows the words you wrote.", "The points you leave out tell you what to study next."]
    : ["The check looks for the situation, your task, your action and the result.", "Each part that is found shows the words you wrote.", "Stories are not scored."];
  return (
    <aside aria-labelledby="how-checked" className="rounded-card border border-line bg-surface p-5 lg:col-start-2 xl:col-start-3">
      <h2 id="how-checked" className="mb-3 font-display text-base font-semibold">How this is checked</h2>
      <ul className="space-y-2.5 text-sm text-ink-2">
        {facts.map((fact) => (
          <li key={fact} className="flex gap-2.5">
            <CircleCheck aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-pine" />
            {fact}
          </li>
        ))}
      </ul>
      <p className="mt-3.5 border-t border-line pt-3.5 text-[13px] text-ink-2">An AI model checks the answer. It can be wrong, so use the feedback for practice.</p>
    </aside>
  );
}

function AnswerForm({ interviewId, question, busy, error, onSubmit }: {
  interviewId: string; question: InterviewQuestion; busy: boolean; error: Error | null; onSubmit: (answer: string) => void;
}) {
  const id = useId();
  const [answer, setAnswer] = useState(() => readDraft(interviewId, question.number));
  const [problem, setProblem] = useState<string>();

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const found = checkAnswer(answer);
    setProblem(found);
    if (found) return focusFirstError(event.currentTarget);
    onSubmit(answer);
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="space-y-4">
      <div>
        <div className={`rounded-card border bg-surface transition-colors focus-within:border-pine focus-within:ring-1 focus-within:ring-pine ${problem ? "border-danger" : "border-control"}`}>
          <label htmlFor={id} className="block px-5 pt-4 text-sm font-semibold">Your answer</label>
          <textarea
            id={id} rows={9} value={answer} readOnly={busy} aria-invalid={Boolean(problem)}
            aria-describedby={`${id}-rule ${id}-count${problem ? ` ${id}-error` : ""}`}
            onChange={(event) => {
              setAnswer(event.target.value);
              saveDraft(interviewId, question.number, event.target.value);
            }}
            className="block w-full resize-y bg-transparent px-5 pt-2.5 pb-4 text-[17px] leading-relaxed outline-none"
          />
          <div className="flex flex-wrap justify-between gap-x-4 gap-y-1.5 border-t border-line px-5 py-3 text-[13px] text-ink-2">
            <span className="inline-flex items-center gap-1.5">
              <Lock aria-hidden="true" className="size-3.5" />
              Draft kept in this browser tab
            </span>
            <span id={`${id}-count`} className="tabular-nums">
              {answer.length.toLocaleString("en")} of {MAX_ANSWER_CHARS.toLocaleString("en")} characters
            </span>
          </div>
        </div>
        <FieldError id={`${id}-error`} error={problem} />
      </div>
      {error && <Alert tone="error">{error.message}</Alert>}
      <div className="flex flex-wrap items-center justify-between gap-x-5 gap-y-3">
        <p id={`${id}-rule`} className="text-sm text-ink-2">You cannot change an answer after sending it.</p>
        <Button type="submit" busy={busy} className="min-h-12 px-5.5">
          Send answer
          {!busy && <ArrowRight aria-hidden="true" />}
        </Button>
      </div>
    </form>
  );
}
