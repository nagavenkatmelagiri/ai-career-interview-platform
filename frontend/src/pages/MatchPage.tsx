import type { ReactNode } from "react";
import { useParams } from "react-router";
import { useJob, useJobStatus } from "../api/jobs";
import { useCompare, useMatchReport } from "../api/matches";
import { useResume, useResumeStatus } from "../api/resumes";
import type { Gap, MatchReport } from "../api/types";
import { PART_KEYS, PART_NAMES, ScorePartsChart } from "../components/charts";
import { Score } from "../components/Score";
import { Alert, Badge, Button, Card, ErrorState, Loading, PageHeader, TextLink } from "../components/ui";
import { formatDateTime, formatPoints } from "../utils/format";

export default function MatchPage() {
  const { jobId = "", resumeId = "" } = useParams();
  const report = useMatchReport({ jobId, resumeId });
  const job = useJob(jobId, useJobStatus(jobId).data);
  const resume = useResume(resumeId, useResumeStatus(resumeId).data);
  const compare = useCompare();

  if (report.error) return <ErrorState error={report.error} onRetry={() => void report.refetch()} />;
  if (!report.data) return <Loading />;

  const { data } = report;
  return (
    <>
      <PageHeader
        title="Match report"
        intro={
          <>
            <TextLink to={`/resumes/${resumeId}`}>{resume.data?.file_name ?? "Resume"}</TextLink> compared with{" "}
            <TextLink to={`/jobs/${jobId}`}>{job.data?.title ?? "job"}</TextLink> on {formatDateTime(data.compared_at)}
          </>
        }
      >
        <Button color="secondary" busy={compare.isPending} onClick={() => compare.mutate({ jobId, resumeId })}>
          Compare again
        </Button>
      </PageHeader>

      <div className="space-y-6">
        {compare.error && <Alert tone="error">{compare.error.message}</Alert>}
        <ScoreCard report={data} />
        <SkillsCard report={data} />
        <GapsCard report={data} />
      </div>
    </>
  );
}

function ScoreCard({ report }: { report: MatchReport }) {
  const { parts, notes, overall_score, text_similarity } = report;
  return (
    <Card title="Overall score">
      <div className="grid items-center gap-6 lg:grid-cols-[auto_1fr]">
        <Score value={overall_score} large />
        <ScorePartsChart parts={parts} />
      </div>
      <dl className="mt-4 divide-y divide-slate-200">
        {PART_KEYS.map((key) => (
          <div key={key} className="py-3">
            <dt className="flex flex-wrap justify-between gap-2 font-medium text-slate-900">
              {PART_NAMES[key]}
              <span className="tabular-nums">
                {formatPoints(parts[key].points)}
                {parts[key].points !== null && ` of ${parts[key].maximum}`}
              </span>
            </dt>
            <dd className="text-sm text-slate-600">{parts[key].explanation}</dd>
          </div>
        ))}
      </dl>
      {notes.length > 0 && (
        <div className="mt-3">
          <Alert tone="warning">
            <ul className="space-y-1">
              {notes.map((note) => (
                <li key={note}>{note}</li>
              ))}
            </ul>
          </Alert>
        </div>
      )}
      {text_similarity.value !== null && (
        <p className="mt-4 text-sm text-slate-600">
          Text similarity: {text_similarity.value}. {text_similarity.note}
        </p>
      )}
    </Card>
  );
}

function SkillsCard({ report }: { report: MatchReport }) {
  return (
    <Card title={`Matched skills (${report.matched_skills.length})`}>
      {report.matched_skills.length === 0 && <p className="text-slate-600">No skills matched.</p>}
      <ul className="divide-y divide-slate-200">
        {report.matched_skills.map((item) => (
          <SkillRow key={item.skill} item={item}>
            {item.options.length > 1 && <p>Met by: {item.met_by.join(", ")}</p>}
            <p>In your resume: {item.resume_source ? `“${item.resume_source}”` : "no source line was saved"}</p>
          </SkillRow>
        ))}
      </ul>
    </Card>
  );
}

function GapsCard({ report }: { report: MatchReport }) {
  const gaps: Gap[] = [...report.related_skills, ...report.missing_skills];
  return (
    <Card title={`Gaps (${gaps.length})`}>
      {gaps.length === 0 && <p className="text-slate-600">Nothing this job asks for is missing.</p>}
      {/* The API has already put the gaps in order of importance. */}
      <ol className="divide-y divide-slate-200">
        {report.priorities.map(({ skill, related_skills_held }) => {
          const gap = gaps.find((item) => item.skill === skill);
          if (!gap) return null;
          return (
            <SkillRow key={skill} item={gap}>
              {related_skills_held.length > 0 && (
                <p>You have something similar: {related_skills_held.join(", ")}. It earns no points.</p>
              )}
              {gap.job_source && <p>In the job: “{gap.job_source}”</p>}
            </SkillRow>
          );
        })}
      </ol>
    </Card>
  );
}

function SkillRow({ item, children }: { item: Gap; children: ReactNode }) {
  return (
    <li className="py-3">
      <span className="flex flex-wrap items-center gap-2 font-medium text-slate-900">
        {item.skill}
        <Badge tone={item.is_required ? "info" : "neutral"}>
          {item.assumed_required ? "Assumed required" : item.is_required ? "Required" : "Preferred"}
        </Badge>
      </span>
      <div className="mt-1 space-y-1 text-sm wrap-anywhere text-slate-600">
        {children}
        {item.years && <p>{item.years}</p>}
      </div>
    </li>
  );
}
