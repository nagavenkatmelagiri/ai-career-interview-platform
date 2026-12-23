import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router";
import { useJobs } from "../api/jobs";
import { useCompare } from "../api/matches";
import { useResumes } from "../api/resumes";
import { SelectField } from "./Field";
import { Alert, Button, EmptyState, ErrorState, Loading, TextLink } from "./ui";

const LIST_SIZE = 100; // The most the API sends at once.

/** Choose a resume and a job and open their report. A page can fix one of them. */
export function CompareForm({ resumeId, jobId }: { resumeId?: string; jobId?: string }) {
  const resumes = useResumes(1, LIST_SIZE);
  const jobs = useJobs(1, LIST_SIZE);
  const compare = useCompare();
  const navigate = useNavigate();
  const [chosenResume, setChosenResume] = useState("");
  const [chosenJob, setChosenJob] = useState("");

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
      <EmptyState title="Nothing to compare yet">
        {needsResume && <p><TextLink to="/resumes">Upload a resume</TextLink> and wait until it is ready.</p>}
        {needsJob && <p><TextLink to="/jobs">Add a job</TextLink> and wait until it is ready.</p>}
      </EmptyState>
    );
  }

  // Start with the newest ones.
  const selectedResume = resumeId ?? (chosenResume || readyResumes[0].id);
  const selectedJob = jobId ?? (chosenJob || readyJobs[0].id);

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const pair = { resumeId: selectedResume, jobId: selectedJob };
    compare.mutate(pair, { onSuccess: () => navigate(`/matches/${pair.jobId}/${pair.resumeId}`) });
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
      {compare.error && <Alert tone="error">{compare.error.message}</Alert>}
      <Button type="submit" busy={compare.isPending}>
        Compare
      </Button>
    </form>
  );
}
