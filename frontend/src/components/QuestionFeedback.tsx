import type { InterviewQuestion, PointResult, StarPart } from "../api/types";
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
    return <p className="text-slate-600">You did not answer this question.</p>;
  }
  return (
    <div className="space-y-5">
      <div>
        <h3 className="mb-1 font-semibold text-slate-900">Your answer</h3>
        <p className="wrap-anywhere whitespace-pre-wrap text-slate-700">{question.answer}</p>
      </div>
      {question.status === "CHECKING" && <Loading label="Your answer is saved. Checking it" />}
      {question.status === "FAILED" && (
        <Alert tone="error">
          <p>{question.error?.message ?? "The answer could not be checked."} Your answer is saved.</p>
          <div className="mt-3">
            <Button color="secondary" busy={isRetrying} onClick={onRetry}>
              Check again
            </Button>
          </div>
        </Alert>
      )}
      {question.points && <Points points={question.points} />}
      {question.star && <Star parts={question.star} tips={question.tips ?? []} />}
    </div>
  );
}

function Points({ points }: { points: PointResult[] }) {
  const covered = points.filter((point) => point.covered).length;
  return (
    <div>
      <h3 className="font-semibold text-slate-900">
        You covered {covered} of {points.length} expected points
      </h3>
      <ul className="mt-2 divide-y divide-slate-200">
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
      <h3 className="flex flex-wrap items-center gap-2 font-semibold text-slate-900">
        Parts of your story <Badge>Not scored</Badge>
      </h3>
      <ul className="mt-2 divide-y divide-slate-200">
        {parts.map(({ part, quote }) => (
          <Row key={part} isFound={quote !== null} found="Found" missing="Not found" title={PART_NAMES[part]} quote={quote} />
        ))}
      </ul>
      {tips.length > 0 && (
        <>
          <h3 className="mt-4 font-semibold text-slate-900">How to improve it</h3>
          <ul className="mt-1 list-disc space-y-1 pl-5 text-slate-700">
            {tips.map((tip) => (
              <li key={tip}>{tip}</li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}

function Row({ isFound, found, missing, title, quote }: {
  isFound: boolean; found: string; missing: string; title: string; quote: string | null;
}) {
  return (
    <li className="py-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <span className="min-w-0 flex-1 text-slate-900">{title}</span>
        <Badge tone={isFound ? "success" : "warning"}>{isFound ? found : missing}</Badge>
      </div>
      {quote && <p className="mt-1 text-sm wrap-anywhere text-slate-600">You wrote: “{quote}”</p>}
    </li>
  );
}
