import { Navigate, useParams } from "react-router";
import { useInterview, useInterviewAction } from "../api/interviews";
import type { Interview, InterviewReport } from "../api/types";
import { DeleteInterview } from "../components/DeleteInterview";
import { QuestionFeedback } from "../components/QuestionFeedback";
import { Score } from "../components/Score";
import { Alert, Badge, ButtonLink, Card, ErrorState, Loading, PageHeader, TextLink } from "../components/ui";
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
        title="Interview report"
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
      <div className="space-y-6">
        <ScoreCard report={data.report} />
        <div className="grid items-start gap-6 lg:grid-cols-2">
          <AreasCard report={data.report} />
          <StudyCard report={data.report} />
        </div>
        <Answers interview={data} />
      </div>
    </>
  );
}

function ScoreCard({ report }: { report: InterviewReport }) {
  return (
    <Card title="Technical score">
      <Score value={report.technical_score} missing="Not scored" large />
      {report.calculation && <p className="mt-3 wrap-anywhere text-slate-700">{report.calculation}</p>}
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
      <p className="mt-4 text-sm text-slate-600">
        A local AI model wrote the technical questions and checked your answers, and it can be wrong. The score is only
        for practice. It does not predict the result of a real interview.
      </p>
    </Card>
  );
}

function AreasCard({ report }: { report: InterviewReport }) {
  return (
    <Card title="Technical topics">
      <AreaList title="Strong: two thirds of the points or more" items={report.strong_areas} />
      <AreaList title="Needs work" items={report.weak_areas} />
    </Card>
  );
}

function AreaList({ title, items }: { title: string; items: string[] }) {
  return (
    <div className="mb-4 last:mb-0">
      <h3 className="mb-2 text-sm font-medium text-slate-600">{title}</h3>
      {items.length === 0 ? (
        <p className="text-slate-700">None</p>
      ) : (
        <ul className="flex flex-wrap gap-2">
          {items.map((item) => (
            <li key={item}>
              <Badge>{item}</Badge>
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
      {isEmpty && <p className="text-slate-700">Nothing was missed.</p>}
      {report.missed_points.map(({ topic, points }, index) => (
        <div key={index} className="mb-4">
          <h3 className="font-medium text-slate-900">{topic}</h3>
          <ul className="mt-1 list-disc space-y-1 pl-5 text-slate-700">
            {points.map((point) => (
              <li key={point}>{point}</li>
            ))}
          </ul>
        </div>
      ))}
      {report.skill_gaps.length > 0 && (
        <>
          <h3 className="font-medium text-slate-900">Skills the job asks for that are not in your resume</h3>
          <ul className="mt-2 flex flex-wrap gap-2">
            {report.skill_gaps.map(({ skill, is_required }) => (
              <li key={skill}>
                <Badge tone={is_required ? "info" : "neutral"}>
                  {skill}: {is_required ? "required" : "preferred"}
                </Badge>
              </li>
            ))}
          </ul>
        </>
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
          <p className="mb-4 font-medium wrap-anywhere text-slate-900">{question.question}</p>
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
