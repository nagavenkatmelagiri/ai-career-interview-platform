import { CircleDashed } from "lucide-react";
import { Navigate, useParams } from "react-router";
import { useInterview, useInterviewAction } from "../api/interviews";
import type { Interview, InterviewReport } from "../api/types";
import { DeleteInterview } from "../components/DeleteInterview";
import { QuestionFeedback } from "../components/QuestionFeedback";
import { ScoreRing } from "../components/Score";
import { Alert, Badge, ButtonLink, Card, ErrorState, Loading, PageHeader, TextLink, type Tone } from "../components/ui";
import { EXPERIENCE_LEVELS, formatDateTime, INTERVIEW_TYPES } from "../utils/format";

export default function InterviewReportPage() {
  const { interviewId = "" } = useParams();
  const interview = useInterview(interviewId);

  if (interview.error && !interview.data) {
    return <ErrorState error={interview.error} onRetry={() => void interview.refetch()} />;
  }
  if (!interview.data) return <Loading />;
  const { data } = interview;
  if (!data.report) return <Navigate to={`/interviews/${data.id}`} replace />;

  return (
    <>
      <PageHeader
        title="Interview report" back={{ to: "/interviews", label: "All interviews" }}
        intro={
          <>
            {INTERVIEW_TYPES[data.interview_type]} interview, {EXPERIENCE_LEVELS[data.difficulty].toLowerCase()}, for{" "}
            <TextLink to={`/jobs/${data.job_id}`}>{data.job_title}</TextLink> with{" "}
            <TextLink to={`/resumes/${data.resume_id}`}>{data.resume_name}</TextLink>
            {data.completed_at && `, finished ${formatDateTime(data.completed_at)}`}
          </>
        }
      >
        <ButtonLink to="/interviews/new" color="secondary">
          New interview
        </ButtonLink>
        <DeleteInterview id={data.id} />
      </PageHeader>
      <div className="grid items-start gap-5 lg:grid-cols-12">
        <div className="min-w-0 lg:col-span-4">
          <ScoreCard report={data.report} />
        </div>
        <div className="min-w-0 space-y-5 lg:col-span-8">
          <StudyCard report={data.report} />
          <AreasCard report={data.report} />
          <Answers interview={data} />
        </div>
      </div>
    </>
  );
}

function ScoreCard({ report }: { report: InterviewReport }) {
  return (
    <Card title="Technical score">
      <div className="flex justify-center py-2">
        <ScoreRing value={report.technical_score} missing="Not scored" />
      </div>
      {report.calculation && <p className="mt-3 text-center text-sm wrap-anywhere text-ink-2">{report.calculation}</p>}
      {report.notes.length > 0 && (
        <div className="mt-4">
          <Alert tone={report.is_final ? "info" : "warning"}>
            <ul className="space-y-1">
              {report.notes.map((note) => (
                <li key={note}>{note}</li>
              ))}
            </ul>
          </Alert>
        </div>
      )}
      <p className="mt-4 border-t border-line pt-4 text-[13px] text-ink-2">
        An AI model wrote the technical questions and checked your answers, and it can be wrong. The score is only for
        practice. It does not predict the result of a real interview.
      </p>
    </Card>
  );
}

function AreasCard({ report }: { report: InterviewReport }) {
  return (
    <Card title="Technical topics">
      <div className="grid gap-x-8 gap-y-5 sm:grid-cols-2">
        <AreaList title="Strong: two thirds of the points or more" items={report.strong_areas} tone="success" />
        <AreaList title="Needs work" items={report.weak_areas} tone="warning" />
      </div>
    </Card>
  );
}

function AreaList({ title, items, tone }: { title: string; items: string[]; tone: Tone }) {
  return (
    <div>
      <h3 className="mb-2 text-sm font-semibold">{title}</h3>
      {items.length === 0 ? (
        <p className="text-ink-2">None</p>
      ) : (
        <ul className="flex flex-wrap gap-2">
          {items.map((item) => (
            <li key={item}>
              <Badge tone={tone}>{item}</Badge>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function StudyCard({ report }: { report: InterviewReport }) {
  const isEmpty = report.missed_points.length === 0 && report.skill_gaps.length === 0;
  return (
    <Card title="What to study">
      {isEmpty && <p className="text-ink-2">Nothing was missed.</p>}
      {report.missed_points.map(({ topic, points }, index) => (
        <div key={index} className="mb-4 last:mb-0">
          <h3 className="font-semibold wrap-anywhere">{topic}</h3>
          <ul className="mt-1.5 space-y-1.5 wrap-anywhere text-ink-2">
            {points.map((point) => (
              <li key={point} className="flex gap-2.5">
                <CircleDashed aria-hidden="true" className="mt-0.5 size-4.5 shrink-0 text-copper" />
                {point}
              </li>
            ))}
          </ul>
        </div>
      ))}
      {report.skill_gaps.length > 0 && (
        <div className="border-t border-line pt-4 first:border-0 first:pt-0">
          <h3 className="font-semibold">Skills the job asks for that are not in your resume</h3>
          <ul className="mt-2 flex flex-wrap gap-2">
            {report.skill_gaps.map(({ skill, is_required }) => (
              <li key={skill}>
                <Badge tone={is_required ? "warning" : "neutral"}>
                  {`${skill}: ${is_required ? "required" : "preferred"}`}
                </Badge>
              </li>
            ))}
          </ul>
        </div>
      )}
    </Card>
  );
}

function Answers({ interview }: { interview: Interview }) {
  const action = useInterviewAction(interview.id);
  return (
    <>
      {action.error && <Alert tone="error">{action.error.message}</Alert>}
      {interview.questions.map((question) => (
        <Card key={question.number} title={`Question ${question.number}: ${question.topic}`}>
          <p className="mb-5 text-base font-medium wrap-anywhere">{question.question}</p>
          <QuestionFeedback
            question={question}
            isRetrying={action.isPending}
            onRetry={() => action.mutate({ type: "retryCheck", number: question.number })}
          />
        </Card>
      ))}
    </>
  );
}
