import { ArrowLeft, ArrowRight, CircleCheck, CircleX } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useParams } from "react-router";
import { usePracticeTest, useSubmitPracticeTest } from "../api/practice";
import type { PracticeTest, TestQuestion } from "../api/types";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { Alert, Badge, Button, ButtonLink, ErrorState, Loading, PageTitle } from "../components/ui";
import { Workspace } from "../components/Workspace";
import { readDraft, saveDraft } from "../utils/drafts";
import { formatDateTime, plural, PRACTICE_AREAS } from "../utils/format";

const BACK = { to: "/practice", label: "Back to all practice tests" };

export default function PracticeTestPage() {
  const { testId = "" } = useParams();
  const { data, error, refetch } = usePracticeTest(testId);
  if (!data) {
    return (
      <Workspace title="Practice test" back={BACK}>
        {error ? <ErrorState error={error} onRetry={() => void refetch()} /> : <Loading />}
      </Workspace>
    );
  }
  return data.submitted_at ? <Result test={data} /> : <Questions key={data.id} test={data} />;
}

/** Answers can be changed, in any order, until the whole test is submitted. */
function Questions({ test }: { test: PracticeTest }) {
  const submit = useSubmitPracticeTest(test.id);
  const [answers, setAnswers] = useState(() => test.questions.map(({ number }) => readChoice(test.id, number)));
  const [index, setIndex] = useState(() => Math.max(0, answers.indexOf(null))); // The first empty one.
  const [isConfirming, setIsConfirming] = useState(false);

  // Take keyboard and screen reader users to the new question.
  const heading = useRef<HTMLLegendElement>(null);
  const lastIndex = useRef(index);
  useEffect(() => {
    if (lastIndex.current === index) return;
    lastIndex.current = index;
    heading.current?.focus();
  }, [index]);

  const question = test.questions[index];
  const count = test.questions.length;
  const left = answers.filter((answer) => answer === null).length;
  const isLast = index === count - 1;
  const progress = `Question ${question.number} of ${count}`;

  function choose(option: number) {
    setAnswers(answers.map((answer, position) => (position === index ? option : answer)));
    saveDraft(test.id, question.number, String(option));
  }

  return (
    <Workspace
      title={`${PRACTICE_AREAS[test.area]} test`} detail="No time limit" back={BACK}
      progress={{ text: `${count - left} of ${count} answered`, done: count - left, total: count }}
    >
      <PageTitle>{progress}</PageTitle>
      <div className="mx-auto max-w-3xl">
        <nav aria-label="Questions" className="mb-7 grid grid-cols-5 gap-2 sm:grid-cols-10">
          {test.questions.map(({ number }, position) => {
            const isAnswered = answers[position] !== null;
            const color = isAnswered ? "border-pine bg-pine text-on-pine" : "border-control bg-surface text-ink hover:bg-sunken";
            return (
              <button
                key={number} type="button" onClick={() => setIndex(position)}
                aria-label={`Question ${number}, ${isAnswered ? "answered" : "empty"}`}
                aria-current={position === index ? "step" : undefined}
                className={`min-h-11 rounded-control border font-semibold transition-colors aria-[current=step]:ring-2 aria-[current=step]:ring-pine aria-[current=step]:ring-offset-2 aria-[current=step]:ring-offset-paper ${color}`}
              >
                {number}
              </button>
            );
          })}
        </nav>

        <div className="mb-3.5 flex flex-wrap items-center gap-2">
          <h1 className="text-sm font-semibold">{progress}</h1>
          <Badge>{question.topic}</Badge>
        </div>
        <fieldset key={question.number} disabled={submit.isPending}>
          <legend ref={heading} tabIndex={-1} className="mb-5 font-display text-xl leading-snug font-semibold tracking-[-0.01em] whitespace-pre-line text-pretty wrap-anywhere outline-none sm:text-2xl">
            {question.text}
          </legend>
          <div className="space-y-2.5">
            {question.options.map((option, position) => (
              <label key={position} className="flex min-h-13 cursor-pointer items-center gap-3 rounded-xl border border-line bg-surface p-3.5 transition-colors hover:bg-sunken has-checked:border-pine has-checked:bg-mist has-focus-visible:outline-3 has-focus-visible:outline-offset-2 has-focus-visible:outline-pine">
                <input
                  type="radio" name={`question-${question.number}`} checked={answers[index] === position}
                  onChange={() => choose(position)} className="size-4 shrink-0 accent-pine outline-none"
                />
                <span className="min-w-0 whitespace-pre-line wrap-anywhere">{option}</span>
              </label>
            ))}
          </div>
        </fieldset>

        {submit.error && !isConfirming && <div className="mt-5"><Alert tone="error">{submit.error.message}</Alert></div>}
        <div className="mt-7 flex flex-wrap gap-2.5">
          <Button color="secondary" disabled={index === 0} onClick={() => setIndex(index - 1)}>
            <ArrowLeft aria-hidden="true" />
            Previous
          </Button>
          {!isLast && (
            <Button color={left === 0 ? "secondary" : "primary"} onClick={() => setIndex(index + 1)}>
              Next
              <ArrowRight aria-hidden="true" />
            </Button>
          )}
          {(isLast || left === 0) && (
            <Button className="ml-auto" busy={submit.isPending} onClick={() => (left > 0 ? setIsConfirming(true) : submit.mutate(answers))}>
              Submit test
            </Button>
          )}
        </div>
        <p className="mt-4 text-sm text-ink-2">You can change every answer until you submit. Answers are kept in this browser tab.</p>
      </div>

      {isConfirming && (
        <ConfirmDialog
          title="Submit with empty questions?" confirmLabel="Submit anyway" busy={submit.isPending} error={submit.error}
          onClose={() => setIsConfirming(false)} onConfirm={() => submit.mutate(answers)}
        >
          <p>{plural(left, "question")} without an answer. Empty questions count as wrong, and you cannot answer them later.</p>
        </ConfirmDialog>
      )}
    </Workspace>
  );
}

function readChoice(testId: string, number: number): number | null {
  const draft = readDraft(testId, number);
  return draft === "" ? null : Number(draft);
}

function Result({ test }: { test: PracticeTest }) {
  const title = `You got ${test.score} of ${test.question_count} right`;
  // Submitting replaces the page, so tell keyboard and screen reader users what is here now.
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    heading.current?.focus({ preventScroll: true });
    window.scrollTo({ top: 0, behavior: "instant" });
  }, []);
  return (
    <Workspace
      title={`${PRACTICE_AREAS[test.area]} test`} detail={`Submitted ${formatDateTime(test.submitted_at!)}`} back={BACK}
      actions={<ButtonLink to="/practice" color="secondary">Take another test</ButtonLink>}
    >
      <PageTitle>{title}</PageTitle>
      <div className="mx-auto max-w-3xl">
        <h1 ref={heading} tabIndex={-1} className="mb-6 font-display text-[26px] leading-tight font-bold tracking-[-0.025em] outline-none sm:text-3xl">{title}</h1>
        <ol className="space-y-4">
          {test.questions.map((question) => <Solution key={question.number} question={question} />)}
        </ol>
      </div>
    </Workspace>
  );
}

function Solution({ question: { number, topic, text, options, chosen, correct, explanation } }: { question: TestQuestion }) {
  const isRight = chosen === correct;
  return (
    <li className="rounded-card border border-line bg-surface p-5 sm:px-6">
      <div className="mb-2.5 flex flex-wrap items-center gap-2">
        <span className="text-sm font-semibold">Question {number}</span>
        <Badge tone={isRight ? "success" : "error"} icon={isRight ? CircleCheck : CircleX}>
          {isRight ? "Right" : chosen === null ? "Not answered" : "Wrong"}
        </Badge>
        <Badge>{topic}</Badge>
      </div>
      <h2 className="mb-3 font-semibold whitespace-pre-line wrap-anywhere">{text}</h2>
      <ul className="space-y-1.5">
        {options.map((option, position) => {
          const isCorrect = position === correct;
          const isWrongChoice = position === chosen && !isCorrect;
          const color = isCorrect ? "border-pine bg-mist" : isWrongChoice ? "border-danger bg-danger-tint" : "border-line";
          return (
            <li key={position} className={`flex flex-wrap justify-between gap-x-4 gap-y-1 rounded-control border px-3.5 py-2.5 ${color}`}>
              <span className="min-w-0 whitespace-pre-line wrap-anywhere">{option}</span>
              {(isCorrect || isWrongChoice) && (
                <span className={`text-[13px] font-semibold ${isCorrect ? "text-pine-strong" : "text-danger"}`}>
                  {isWrongChoice ? "Your answer" : position === chosen ? "Your answer, correct" : "Correct answer"}
                </span>
              )}
            </li>
          );
        })}
      </ul>
      <p className="mt-3.5 text-ink-2 whitespace-pre-line wrap-anywhere">{explanation}</p>
    </li>
  );
}
