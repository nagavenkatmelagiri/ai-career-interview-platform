import { Briefcase, MessagesSquare } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router";
import { useCompare, useSuggestedJobs } from "../api/matches";
import type { SuggestedJob } from "../api/types";
import { plural } from "../utils/format";
import { ApplyLink } from "./ApplyLink";
import { Ring } from "./Meter";
import { Alert, Badge, Button, ButtonLink, Card, EmptyState, ErrorState, Loading, TextLink } from "./ui";

const FIRST_JOBS = 5;
const FIRST_SKILLS = 6;

/** The open jobs that fit a resume, best first. */
export function SuggestedJobs({ resumeId }: { resumeId: string }) {
  const { data, error, refetch } = useSuggestedJobs(resumeId);
  const compare = useCompare();
  const navigate = useNavigate();
  const [showAll, setShowAll] = useState(false);

  const jobs = data?.results ?? [];
  const shown = showAll ? jobs : jobs.slice(0, FIRST_JOBS);
  return (
    <Card title="Jobs that fit this resume">
      {error && <ErrorState error={error} onRetry={() => void refetch()} />}
      {!data && !error && <Loading />}
      {data && jobs.length === 0 && (
        <EmptyState title={data.open_jobs === 0 ? "No open jobs yet" : "No fitting jobs yet"} icon={Briefcase}>
          {data.open_jobs === 0
            ? "Jobs appear here as soon as an administrator adds them."
            : "No open job asks for a technical skill found in this resume."}
        </EmptyState>
      )}
      {data && jobs.length > 0 && (
        <>
          <p className="text-sm text-ink-2">
            {data.suitable_jobs} of {plural(data.open_jobs, "open job")} {data.suitable_jobs === 1 ? "asks" : "ask"} for skills in your resume.
            {data.suitable_jobs > jobs.length && ` These are the best ${jobs.length}.`}
          </p>
          {compare.error && <div className="mt-3"><Alert tone="error">{compare.error.message}</Alert></div>}
          <ol className="divide-y divide-line">
            {shown.map((job) => (
              <JobItem
                key={job.job_id} job={job} resumeId={resumeId}
                busy={compare.isPending && compare.variables.jobId === job.job_id}
                onOpen={() => {
                  const pair = { jobId: job.job_id, resumeId };
                  if (!compare.isPending) {
                    compare.mutate(pair, { onSuccess: () => navigate(`/matches/${pair.jobId}/${pair.resumeId}`) });
                  }
                }}
              />
            ))}
          </ol>
          {jobs.length > FIRST_JOBS && (
            <Button color="secondary" onClick={() => setShowAll(!showAll)}>
              {showAll ? "Show fewer" : `Show all ${jobs.length}`}
            </Button>
          )}
        </>
      )}
    </Card>
  );
}

function JobItem({ job, resumeId, busy, onOpen }: {
  job: SuggestedJob; resumeId: string; busy: boolean; onOpen: () => void;
}) {
  const place = [job.company, job.location].filter(Boolean).join(", ");
  return (
    <li className="flex gap-4 py-5">
      <Ring value={job.overall_score} size={56}>
        <span className="font-display text-base font-bold">
          {Math.round(job.overall_score)}
          <span className="sr-only"> out of 100</span>
        </span>
      </Ring>
      <div className="min-w-0 flex-1 space-y-3">
        <div>
          <h3 className="wrap-anywhere"><TextLink to={`/jobs/${job.job_id}`}>{job.title}</TextLink></h3>
          {place && <p className="text-[13px] wrap-anywhere text-ink-3">{place}</p>}
        </div>
        <SkillLine label="You have" skills={job.matched_skills} tone="success" />
        {job.missing_required.length > 0
          ? <SkillLine label="Required, not found" skills={job.missing_required} tone="warning" />
          : <p className="text-sm text-ink-2">Every required skill was found in your resume.</p>}
        {!job.experience.startsWith("Not assessed") && <p className="text-sm text-ink-2">{job.experience}</p>}
        <div className="flex flex-wrap items-center gap-2.5">
          <ApplyLink job={{ id: job.job_id, title: job.title }} resumeId={resumeId} />
          <Button color="secondary" busy={busy} aria-label={`See the full match for ${job.title}`} onClick={onOpen}>
            See the full match
          </Button>
          <ButtonLink color="secondary" to={`/interviews/new?resume=${resumeId}&job=${job.job_id}`}>
            <MessagesSquare aria-hidden="true" />
            <span>Practise <span className="sr-only">for {job.title}</span></span>
          </ButtonLink>
        </div>
      </div>
    </li>
  );
}

function SkillLine({ label, skills, tone }: { label: string; skills: string[]; tone: "success" | "warning" }) {
  const more = skills.length - FIRST_SKILLS;
  return (
    <div className="flex flex-wrap items-center gap-1.5 text-sm">
      <span className="mr-1 text-ink-2">{label}:</span>
      {skills.slice(0, FIRST_SKILLS).map((skill) => <Badge key={skill} tone={tone}>{skill}</Badge>)}
      {more > 0 && <span className="text-ink-2">and {more} more</span>}
    </div>
  );
}
