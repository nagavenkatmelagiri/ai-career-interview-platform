import { useRef, useState, type FormEvent } from "react";
import { useNavigate } from "react-router";
import { toApiError } from "../api/errors";
import { useCreateJob, useJobs } from "../api/jobs";
import { focusFirstError, TextArea, TextField } from "../components/Field";
import { Alert, Button, Card, EmptyState, ErrorState, Loading, PageHeader, Pagination, StatusBadge, TextLink } from "../components/ui";
import { formatDate } from "../utils/format";
import { checkJobText, checkLength, checkRequired, collectErrors, MAX_JOB_CHARS } from "../utils/validation";

const PAGE_SIZE = 10;
const EMPTY = { title: "", company: "", location: "", text: "" };

export default function JobsPage() {
  const [page, setPage] = useState(1);
  const jobs = useJobs(page, PAGE_SIZE);

  return (
    <>
      <PageHeader title="Jobs" intro="Paste a job post to see what it asks for." />
      <div className="space-y-6">
        <NewJobCard />
        <Card title="Your jobs">
          {jobs.error && <ErrorState error={jobs.error} onRetry={() => void jobs.refetch()} />}
          {jobs.isPending && <Loading />}
          {jobs.data?.count === 0 && <EmptyState title="No jobs yet">Add a job post above.</EmptyState>}
          {jobs.data && jobs.data.count > 0 && (
            <>
              <ul className="divide-y divide-slate-200">
                {jobs.data.results.map((job) => (
                  <li key={job.id} className="flex items-center justify-between gap-4 py-3">
                    <div className="min-w-0">
                      <div className="wrap-anywhere">
                        <TextLink to={`/jobs/${job.id}`}>{job.title}</TextLink>
                      </div>
                      <p className="text-sm wrap-anywhere text-slate-600">
                        {[job.company, job.location, `added ${formatDate(job.created_at)}`].filter(Boolean).join(" · ")}
                      </p>
                    </div>
                    <StatusBadge status={job.status} ready={job.ready_to_match} />
                  </li>
                ))}
              </ul>
              <Pagination page={page} pageSize={PAGE_SIZE} count={jobs.data.count} onChange={setPage} />
            </>
          )}
        </Card>
      </div>
    </>
  );
}

function NewJobCard() {
  const form = useRef<HTMLFormElement>(null);
  const [values, setValues] = useState(EMPTY);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const create = useCreateJob();
  const navigate = useNavigate();

  const bind = (name: keyof typeof EMPTY) => ({
    value: values[name],
    onChange: (event: { target: { value: string } }) => setValues({ ...values, [name]: event.target.value }),
    error: errors[name],
  });

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const found = collectErrors({
      title: checkRequired(values.title, "Enter a job title.") ?? checkLength(values.title, 200),
      company: checkLength(values.company, 150),
      location: checkLength(values.location, 150),
      text: checkJobText(values.text),
    });
    setErrors(found);
    if (Object.keys(found).length > 0) return focusFirstError(event.currentTarget);
    create.mutate(values, {
      onSuccess: (job) => navigate(`/jobs/${job.id}`),
      onError: (error) => {
        setErrors(toApiError(error).fieldErrors);
        if (form.current) focusFirstError(form.current);
      },
    });
  }

  return (
    <Card title="Add a job">
      <form ref={form} onSubmit={handleSubmit} noValidate className="space-y-4">
        <TextField label="Job title" {...bind("title")} />
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField label="Company (optional)" {...bind("company")} />
          <TextField label="Location (optional)" {...bind("location")} />
        </div>
        <TextArea
          label="Job description" rows={10} {...bind("text")}
          hint={`Paste the text itself, because links are not opened. ${values.text.length.toLocaleString("en")} of ${MAX_JOB_CHARS.toLocaleString("en")} characters.`}
        />
        {create.error && <Alert tone="error">{create.error.message}</Alert>}
        <Button type="submit" busy={create.isPending}>
          Add job
        </Button>
      </form>
    </Card>
  );
}
