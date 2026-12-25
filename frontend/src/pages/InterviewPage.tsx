import { useState, type FormEvent } from "react";
import { Navigate, useNavigate, useParams } from "react-router";
import { useInterview, useInterviewAction } from "../api/interviews";
import type { Interview, InterviewQuestion } from "../api/types";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { DeleteInterview } from "../components/DeleteInterview";
import { focusFirstError, TextArea } from "../components/Field";
import { QuestionFeedback } from "../components/QuestionFeedback";
import { Alert, Badge, Button, ButtonLink, Card, ErrorState, Loading, PageHeader } from "../components/ui";
import { readDraft, saveDraft } from "../utils/drafts";
import { INTERVIEW_TYPES } from "../utils/format";
import { checkAnswer, MAX_ANSWER_CHARS } from "../utils/validation";

export default function InterviewPage() {
  const { interviewId = "" } = useParams();
  const interview = useInterview(interviewId);
  const action = useInterviewAction(interviewId);

  if (interview.error && !interview.data) {
    return <ErrorState error={interview.error} onRetry={() => void interview.refetch()} />;
  }
  if (!interview.data) return <Loading />;

  const { data } = interview;
  if (data.status === "PREPARING") {
    return (
      <>
        <PageHeader title="Getting your interview ready" intro={titleOf(data)}>
          <DeleteInterview id={data.id} />
        </PageHeader>
        <Card>
          <Loading label="Writing your questions. This usually takes less than a minute" />
        </Card>
      </>
    );
  }
  if (data.status === "FAILED") {
    return (
      <>
        <PageHeader title="Your interview could not start" intro={titleOf(data)}>
          <DeleteInterview id={data.id} />
        </PageHeader>
        <Alert tone="error">{data.error?.message ?? "The questions could not be written."}</Alert>
        {action.error && <Alert tone="error">{action.error.message}</Alert>}
        <div className="mt-4">
          <Button busy={action.isPending} onClick={() => action.mutate({ type: "retryQuestions" })}>
            Try again
          </Button>
        </div>
      </>
    );
  }
  return <Questions interview={data} />;
}

const titleOf = (interview: Interview) =>
  `${INTERVIEW_TYPES[interview.interview_type]} interview for ${interview.job_title}${interview.company ? `, ${interview.company}` : ""}`;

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
  const reportPath = `/interviews/${interview.id}/report`;
  if (!question) return <Navigate to={reportPath} replace />;

  const left = interview.question_count - interview.answered_count;
  return (
    <>
      <PageHeader title={`Question ${question.number} of ${interview.question_count}`} intro={titleOf(interview)}>
        {!isComplete && (
          <Button color="secondary" onClick={() => setIsFinishing(true)}>
            Finish early
          </Button>
        )}
        <DeleteInterview id={interview.id} />
      </PageHeader>
      <Card>
        <div className="mb-3 flex flex-wrap gap-2">
          <Badge tone="info">{question.kind === "technical" ? "Technical" : "Behavioural, not scored"}</Badge>
          <Badge>{question.topic}</Badge>
        </div>
        <h2 className="mb-5 text-lg font-semibold wrap-anywhere text-slate-900">{question.question}</h2>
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
          <>
            <QuestionFeedback
              question={question}
              isRetrying={action.isPending}
              onRetry={() => action.mutate({ type: "retryCheck", number: question.number })}
            />
            {action.error && <Alert tone="error">{action.error.message}</Alert>}
            <div className="mt-6">
              {isComplete ? (
                <ButtonLink to={reportPath}>See the report</ButtonLink>
              ) : (
                <Button onClick={() => setAnswered(null)}>Next question</Button>
              )}
            </div>
          </>
        )}
      </Card>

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
    </>
  );
}

function AnswerForm({ interviewId, question, busy, error, onSubmit }: {
  interviewId: string; question: InterviewQuestion; busy: boolean; error: Error | null; onSubmit: (answer: string) => void;
}) {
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
      <TextArea
        label="Your answer" rows={9} value={answer} error={problem} readOnly={busy}
        hint={`${answer.length.toLocaleString("en")} of ${MAX_ANSWER_CHARS.toLocaleString("en")} characters. You cannot change an answer after sending it.`}
        onChange={(event) => {
          setAnswer(event.target.value);
          saveDraft(interviewId, question.number, event.target.value);
        }}
      />
      {error && <Alert tone="error">{error.message}</Alert>}
      <Button type="submit" busy={busy}>
        Send answer
      </Button>
    </form>
  );
}
