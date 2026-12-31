import { CircleCheck, CircleDashed, Lightbulb } from "lucide-react";
import type { InterviewQuestion, PointResult, StarPart } from "../api/types";
import { interviewProblem } from "../utils/format";
import { Quote } from "./Quote";
import { Alert, Badge, Button, Loading } from "./ui";

const PART_NAMES: Record<StarPart["part"], string> = {
  situation: "Situation",
  task: "Task",
  action: "Action",
  result: "Result",
};

interface QuestionFeedbackProps {
  question: InterviewQuestion;
  isRetrying: boolean;
  onRetry: () => void;
}

/** A person's answer and what was found in it. */
export function QuestionFeedback({ question, isRetrying, onRetry }: QuestionFeedbackProps) {
  if (question.status === "NOT_ANSWERED") {
    return <p className="text-ink-2">You did not answer this question.</p>;
  }
  return (
    <div className="space-y-6">
      {question.status === "CHECKING" && <Loading label="Your answer is saved. Checking it" />}
      {question.status === "FAILED" && (
        <Alert tone="error">
          <p>{interviewProblem(question.error, "The answer could not be checked.")} Your answer is saved.</p>
          <div className="mt-3">
            <Button color="secondary" busy={isRetrying} onClick={onRetry}>
              Check again
            </Button>
          </div>
        </Alert>
      )}
      {question.points && <Points points={question.points} />}
      {question.star && <Star parts={question.star} tips={question.tips ?? []} />}
      <div className="rounded-xl bg-paper px-4.5 py-4">
        <h3 className="mb-1 text-sm font-semibold">Your answer</h3>
        <p className="wrap-anywhere whitespace-pre-wrap text-ink-2">{question.answer}</p>
      </div>
    </div>
  );
}

const HEADING = "font-display text-xl leading-snug font-semibold";

function Points({ points }: { points: PointResult[] }) {
  const covered = points.filter((point) => point.covered).length;
  return (
    <div>
      <div className="mb-2 flex flex-wrap items-center justify-between gap-3">
        <h3 className={HEADING}>
          You covered {covered} of {points.length} expected points
        </h3>
        <span aria-hidden="true" className="flex gap-1">
          {points.map((point, index) => (
            <span key={point.point} className={`h-2 w-9 rounded-full ${index < covered ? "bg-pine" : "bg-track"}`} />
          ))}
        </span>
      </div>
      <ul className="divide-y divide-line">
        {points.map((point) => (
          <Row key={point.point} isFound={point.covered} found="Covered" missing="Missed" title={point.point} quote={point.quote} />
        ))}
      </ul>
    </div>
  );
}

function Star({ parts, tips }: { parts: StarPart[]; tips: string[] }) {
  return (
    <div>
      <h3 className={`mb-2 flex flex-wrap items-center gap-2.5 ${HEADING}`}>
        Parts of your story <Badge>Not scored</Badge>
      </h3>
      <ul className="divide-y divide-line">
        {parts.map(({ part, quote }) => (
          <Row key={part} isFound={quote !== null} found="Found" missing="Not found" title={PART_NAMES[part]} quote={quote} />
        ))}
      </ul>
      {tips.length > 0 && (
        <div className="mt-4 flex gap-3 rounded-xl bg-info-tint px-4.5 py-4">
          <Lightbulb aria-hidden="true" className="mt-0.5 size-5 shrink-0 text-info" strokeWidth={1.75} />
          <div>
            <h3 className="font-semibold">How to improve it</h3>
            <ul className="mt-1 list-disc space-y-1 pl-4 text-ink-2">
              {tips.map((tip) => (
                <li key={tip}>{tip}</li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </div>
  );
}

function Row({ isFound, found, missing, title, quote }: {
  isFound: boolean; found: string; missing: string; title: string; quote: string | null;
}) {
  const Icon = isFound ? CircleCheck : CircleDashed;
  return (
    <li className="flex gap-3 py-3.5">
      <Icon aria-hidden="true" className={`mt-0.5 size-5 shrink-0 ${isFound ? "text-pine" : "text-copper"}`} />
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-start justify-between gap-x-3 gap-y-1.5">
          <span className="min-w-0 flex-1 basis-48 font-semibold">{title}</span>
          <Badge tone={isFound ? "success" : "warning"}>{isFound ? found : missing}</Badge>
        </div>
        {quote && <p className="mt-1 wrap-anywhere text-ink-2">You wrote: <Quote text={quote} /></p>}
      </div>
    </li>
  );
}
