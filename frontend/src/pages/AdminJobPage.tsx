import { Trash2 } from "lucide-react";
import { useState } from "react";
import { useNavigate, useParams } from "react-router";
import { useAdminJob, useDeleteAdminJob, useUpdateAdminJob } from "../api/adminJobs";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { JobForm } from "../components/JobForm";
import { JobQuestions } from "../components/JobQuestions";
import { ProcessingNotice } from "../components/ProcessingNotice";
import { RequirementsCard } from "../components/RequirementsCard";
import { useToast } from "../components/toast-context";
import { Badge, Button, ButtonLink, Card, ErrorState, Loading, PageHeader, StatusBadge } from "../components/ui";
import { formatDate } from "../utils/format";

/** Administrators only: change, open, close or delete a shared job. */
export default function AdminJobPage() {
  const { jobId = "" } = useParams();
  const job = useAdminJob(jobId);
  const save = useUpdateAdminJob(jobId);
  const toggle = useUpdateAdminJob(jobId);
  const retry = useUpdateAdminJob(jobId);
  const remove = useDeleteAdminJob();
  const navigate = useNavigate();
  const showToast = useToast();
  const [isConfirming, setIsConfirming] = useState(false);

  if (job.error) return <ErrorState error={job.error} onRetry={() => void job.refetch()} />;
  if (!job.data) return <Loading />;

  const { title, company, location, text, created_at, is_open, ready_to_match, requirements, minimum_years } = job.data;
  return (
    <>
      <PageHeader
        title={title} back={{ to: "/admin/jobs", label: "Manage jobs" }}
        intro={
          <span className="flex flex-wrap items-center gap-x-2.5 gap-y-1.5">
            {is_open ? <Badge tone="success">Open</Badge> : <Badge>Closed</Badge>}
            <StatusBadge status={job.data.status} ready={ready_to_match} />
            {`added ${formatDate(created_at)}`}
          </span>
        }
      >
        <ButtonLink color="secondary" to={`/admin/applications?job=${jobId}`}>Applicants</ButtonLink>
        <Button
          color="secondary" busy={toggle.isPending}
          onClick={() => toggle.mutate({ is_open: !is_open }, { onSuccess: () => showToast(is_open ? "Job closed" : "Job opened") })}
        >
          {is_open ? "Close job" : "Open job"}
        </Button>
        <Button color="dangerOutline" onClick={() => setIsConfirming(true)}>
          <Trash2 aria-hidden="true" />
          Delete
        </Button>
      </PageHeader>

      <div className="space-y-5">
        {toggle.error && <ErrorState error={toggle.error} />}
        <ProcessingNotice
          item={{ ...job.data, can_retry: true }} what="job"
          retry={{ mutate: () => retry.mutate({}), isPending: retry.isPending, error: retry.error }}
        />
        <div className="grid items-start gap-5 lg:grid-cols-12">
          <Card title="Edit the job" className="lg:col-span-7">
            <p className="mb-4 text-sm text-ink-2">
              {is_open
                ? "Users see this job once its text has been read."
                : "Users cannot find this job. People who have used it can still read their reports."}{" "}
              After a change to the title or text, the job is read again. Earlier reports stay as they are.
            </p>
            <JobForm
              key={jobId} initial={{ title, company: company ?? "", location: location ?? "", text }}
              submitLabel="Save changes" busy={save.isPending} error={save.error}
              onSubmit={(changes, showErrors) =>
                save.mutate(changes, { onSuccess: () => showToast("Job saved"), onError: showErrors })
              }
            />
          </Card>
          {ready_to_match && (
            <div className="min-w-0 lg:col-span-5">
              <RequirementsCard requirements={requirements} minimumYears={minimum_years} />
            </div>
          )}
        </div>
        <JobQuestions key={jobId} jobId={jobId} />
      </div>

      {isConfirming && (
        <ConfirmDialog
          title="Delete this job?" confirmLabel="Delete job" busy={remove.isPending} error={remove.error}
          onClose={() => setIsConfirming(false)}
          onConfirm={() =>
            remove.mutate(jobId, {
              onSuccess: () => {
                showToast("Job deleted");
                navigate("/admin/jobs");
              },
            })
          }
        >
          <p>
            The job and its interview questions will be <strong>erased permanently</strong>. This cannot be undone. A job that people have already
            used cannot be deleted; close it instead.
          </p>
        </ConfirmDialog>
      )}
    </>
  );
}
