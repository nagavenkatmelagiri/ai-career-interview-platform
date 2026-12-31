import { ArrowRight, MessagesSquare, RefreshCw } from "lucide-react";
import { useState, type ReactNode } from "react";
import { useParams } from "react-router";
import { useJob, useJobStatus } from "../api/jobs";
import { useCompare, useMatchReport } from "../api/matches";
import { useResume, useResumeStatus } from "../api/resumes";
import type { Gap, MatchedSkill, MatchReport } from "../api/types";
import { ApplyLink } from "../components/ApplyLink";
import { Meter } from "../components/Meter";
import { Quote } from "../components/Quote";
import { ScoreRing } from "../components/Score";
import { useToast } from "../components/toast-context";
import { Alert, Badge, Button, ButtonLink, Card, ErrorState, Loading, PageHeader, TextLink } from "../components/ui";
import { formatDateTime, formatPoints, PART_KEYS, PART_NAMES } from "../utils/format";

const FIRST_SKILLS = 6;

export default function MatchPage() {
  const { jobId = "", resumeId = "" } = useParams();
  const report = useMatchReport({ jobId, resumeId });
  const job = useJob(jobId, useJobStatus(jobId).data);
  const resume = useResume(resumeId, useResumeStatus(resumeId).data);
  const compare = useCompare();
  const showToast = useToast();

  if (report.error) return <ErrorState error={report.error} onRetry={() => void report.refetch()} />;
  if (!report.data) return <Loading />;

  const { data } = report;
  return (
    <>
      <PageHeader
        title="Match report" back={{ to: "/matches", label: "All matches" }}
        intro={
          <>
            <TextLink to={`/resumes/${resumeId}`}>{resume.data?.file_name ?? "Resume"}</TextLink> compared with{" "}
            <TextLink to={`/jobs/${jobId}`}>{job.data?.title ?? "job"}</TextLink> on {formatDateTime(data.compared_at)}
          </>
        }
      >
        <Button
          color="secondary" busy={compare.isPending}
          onClick={() => compare.mutate({ jobId, resumeId }, { onSuccess: () => showToast("The report is up to date") })}
        >
          {!compare.isPending && <RefreshCw aria-hidden="true" />}
          Compare again
        </Button>
        <ButtonLink to={`/interviews/new?resume=${resumeId}&job=${jobId}`}>
          <MessagesSquare aria-hidden="true" />
          Practise for this job
        </ButtonLink>
        {job.data?.is_shared && job.data.is_open && (
          <ApplyLink job={{ id: jobId, title: job.data.title }} resumeId={resumeId} color="secondary" />
        )}
      </PageHeader>

      {compare.error && <div className="mb-5"><Alert tone="error">{compare.error.message}</Alert></div>}
      <div className="grid items-start gap-5 lg:grid-cols-12">
        <div className="min-w-0 space-y-5 lg:col-span-4">
          <ScoreCard report={data} />
          <SimilarityCard similarity={data.text_similarity} />
        </div>
        <div className="min-w-0 space-y-5 lg:col-span-8">
          <MatchedCard skills={data.matched_skills} />
          <GapsCard report={data} />
        </div>
      </div>
    </>
  );
}

function ScoreCard({ report }: { report: MatchReport }) {
  const { parts, notes, overall_score } = report;
  const found = report.matched_skills.length;
  const total = found + report.related_skills.length + report.missing_skills.length;
  return (
    <Card title="Overall score">
      <div className="flex flex-col items-center gap-3.5 pt-1 pb-2 text-center">
        <ScoreRing value={overall_score} />
        {total > 0 && (
          <p className="max-w-[30ch] text-ink-2">{found} of the {total} things this job asks for were found in your resume.</p>
        )}
      </div>
      <dl className="divide-y divide-line">
        {PART_KEYS.map((key) => {
          const { points, maximum, explanation } = parts[key];
          return (
            <div key={key} className="py-4">
              <dt className="mb-1.75 flex flex-wrap justify-between gap-x-3 text-sm">
                <span className="font-semibold">{PART_NAMES[key]}</span>
                <span className="tabular-nums">
                  {formatPoints(points)}
                  {points !== null && ` of ${maximum}`}
                </span>
              </dt>
              {points !== null && maximum !== null && <dd aria-hidden="true" className="mb-1.75"><Meter value={points} maximum={maximum} className="h-2.5" /></dd>}
              <dd className="text-[13px] text-ink-2">{explanation}</dd>
            </div>
          );
        })}
      </dl>
      {notes.length > 0 && (
        <Alert tone="warning">
          <ul className="space-y-1">
            {notes.map((note) => (
              <li key={note}>{note}</li>
            ))}
          </ul>
        </Alert>
      )}
    </Card>
  );
}

/** Blue, because it is information and earns no points. */
function SimilarityCard({ similarity: { value, note } }: { similarity: MatchReport["text_similarity"] }) {
  if (value === null) return null;
  return (
    <Card title="Similarity in meaning" action={<span className="font-semibold tabular-nums">{value}</span>}>
      <div aria-hidden="true" className="relative mx-2 my-2.5 h-2 rounded-full bg-track">
        <span
          className="absolute top-1/2 size-4 -translate-1/2 rounded-full border-3 border-surface bg-info"
          style={{ left: `${Math.min(1, Math.max(0, value)) * 100}%` }}
        />
      </div>
      <p className="mt-3 text-[13px] text-ink-2">{note}</p>
    </Card>
  );
}

function MatchedCard({ skills }: { skills: MatchedSkill[] }) {
  const [showsAll, setShowsAll] = useState(false);
  const hidden = showsAll ? 0 : Math.max(0, skills.length - FIRST_SKILLS);
  return (
    <Card title={`Found in your resume (${skills.length})`}>
      {skills.length === 0 && <p className="text-ink-2">Nothing this job asks for was found.</p>}
      <ul className="divide-y divide-line">
        {skills.slice(0, skills.length - hidden).map((item) => (
          <li key={item.skill} className="grid items-center gap-x-4 gap-y-1.5 py-3.5 md:grid-cols-[minmax(0,2fr)_1.25rem_minmax(0,3fr)]">
            <SkillName item={item} />
            <ArrowRight aria-hidden="true" className="hidden size-4.5 text-pine md:block" />
            <div className="min-w-0 wrap-anywhere">
              <p>{item.resume_source ? <Quote text={item.resume_source} terms={item.met_by} /> : <span className="text-ink-2">No source line was saved.</span>}</p>
              <Details item={item}>
                {item.options.length > 1 && <p>Met by {item.met_by.join(", ")}</p>}
              </Details>
            </div>
          </li>
        ))}
      </ul>
      {hidden > 0 && (
        <Button color="secondary" className="mt-3" onClick={() => setShowsAll(true)}>
          Show {hidden} more
        </Button>
      )}
    </Card>
  );
}

function GapsCard({ report }: { report: MatchReport }) {
  const gaps: Gap[] = [...report.related_skills, ...report.missing_skills];
  return (
    <Card title={gaps.length > 0 ? `Learn these, in this order (${gaps.length})` : "Gaps (0)"}>
      {gaps.length === 0 && <p className="text-ink-2">Nothing this job asks for is missing.</p>}
      {/* The API has already put the gaps in order of importance. */}
      <ol className="divide-y divide-line">
        {report.priorities.map(({ skill, related_skills_held }, index) => {
          const gap = gaps.find((item) => item.skill === skill);
          if (!gap) return null;
          return (
            <li key={skill} className="flex gap-3.5 py-4">
              <span aria-hidden="true" className={`grid size-8 shrink-0 place-items-center rounded-control font-bold ${gap.is_required ? "bg-copper text-on-copper" : "bg-copper-tint text-copper-strong"}`}>
                {index + 1}
              </span>
              <div className="min-w-0 flex-1 wrap-anywhere">
                <SkillName item={gap} />
                <Details item={gap}>
                  {related_skills_held.length > 0 && (
                    <p>You have something similar: {related_skills_held.join(", ")}. It earns no points.</p>
                  )}
                  {gap.job_source && <p>In the job: “{gap.job_source}”</p>}
                </Details>
              </div>
            </li>
          );
        })}
      </ol>
    </Card>
  );
}

function SkillName({ item }: { item: Gap }) {
  return (
    <p className="flex flex-wrap items-center gap-x-2.5 gap-y-1.5 font-semibold wrap-anywhere">
      {item.skill}
      <Badge>{item.assumed_required ? "Assumed required" : item.is_required ? "Required" : "Preferred"}</Badge>
    </p>
  );
}

function Details({ item, children }: { item: Gap; children: ReactNode }) {
  return (
    <div className="mt-0.5 space-y-0.5 text-[13px] text-ink-2">
      {children}
      {item.years && <p>{item.years}</p>}
    </div>
  );
}
