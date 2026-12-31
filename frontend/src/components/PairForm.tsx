import { useState, type FormEvent, type ReactNode } from "react";
import { useJobs } from "../api/jobs";
import { useResumes } from "../api/resumes";
import { SelectField } from "./Field";
import { Alert, Button, EmptyState, ErrorState, Loading, TextLink } from "./ui";

const LIST_SIZE = 100; // The most the API sends at once.

export interface Pair {
  jobId: string;
  resumeId: string;
}

interface PairFormProps extends Partial<Pair> {
  suggested?: { resumeId: string | null; jobId: string | null }; // Chosen at first, but can be changed.
  submitLabel: string;
  busy: boolean;
  error: Error | null;
  onSubmit: (pair: Pair) => void;
  children?: ReactNode; // More fields, shown above the button.
}

/** Choose an analyzed resume and job. A page can fix one of them. */
export function PairForm({ resumeId, jobId, suggested, submitLabel, busy, error, onSubmit, children }: PairFormProps) {
  const resumes = useResumes(1, LIST_SIZE);
  const jobs = useJobs(1, LIST_SIZE);
  const [chosenResume, setChosenResume] = useState(suggested?.resumeId ?? "");
  const [chosenJob, setChosenJob] = useState(suggested?.jobId ?? "");

  const problem = resumes.error ?? jobs.error;
  if (problem) {
    return <ErrorState error={problem} onRetry={() => void Promise.all([resumes.refetch(), jobs.refetch()])} />;
  }
  if (!resumes.data || !jobs.data) return <Loading />;

  const readyResumes = resumes.data.results.filter((resume) => resume.ready_to_match);
  const readyJobs = jobs.data.results.filter((job) => job.ready_to_match);
  const needsResume = !resumeId && readyResumes.length === 0;
  const needsJob = !jobId && readyJobs.length === 0;
  if (needsResume || needsJob) {
    return (
      <EmptyState title="A resume and a job are needed first">
        {needsResume && <p><TextLink to="/resumes">Upload a resume</TextLink> and wait until it is ready.</p>}
        {needsJob && <p>There are no open jobs yet. New ones appear on the <TextLink to="/jobs">Jobs page</TextLink>.</p>}
      </EmptyState>
    );
  }

  // Start with the newest ones.
  const pick = (ready: { id: string }[], chosen: string) => (ready.find((item) => item.id === chosen) ?? ready[0]).id;
  const selectedResume = resumeId ?? pick(readyResumes, chosenResume);
  const selectedJob = jobId ?? pick(readyJobs, chosenJob);

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    onSubmit({ resumeId: selectedResume, jobId: selectedJob });
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      {!resumeId && (
        <SelectField label="Resume" value={selectedResume} onChange={(event) => setChosenResume(event.target.value)}>
          {readyResumes.map((resume) => (
            <option key={resume.id} value={resume.id}>
              {resume.file_name}
            </option>
          ))}
        </SelectField>
      )}
      {!jobId && (
        <SelectField label="Job" value={selectedJob} onChange={(event) => setChosenJob(event.target.value)}>
          {readyJobs.map((job) => (
            <option key={job.id} value={job.id}>
              {job.company ? `${job.title}, ${job.company}` : job.title}
            </option>
          ))}
        </SelectField>
      )}
      {children}
      {error && <Alert tone="error">{error.message}</Alert>}
      <Button type="submit" busy={busy}>
        {submitLabel}
      </Button>
    </form>
  );
}
