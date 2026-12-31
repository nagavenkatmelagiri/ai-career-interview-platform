import { MessagesSquare, Trash2 } from "lucide-react";
import { useState } from "react";
import { useNavigate, useParams } from "react-router";
import { useDeleteJob, useJob, useJobStatus } from "../api/jobs";
import { ApplyLink } from "../components/ApplyLink";
import { CompareForm } from "../components/CompareForm";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { ProcessingNotice } from "../components/ProcessingNotice";
import { RequirementsCard } from "../components/RequirementsCard";
import { useToast } from "../components/toast-context";
import { Alert, Button, ButtonLink, Card, ErrorState, Loading, PageHeader, StatusBadge } from "../components/ui";
import { formatDate } from "../utils/format";

export default function JobPage() {
  const { jobId = "" } = useParams();
  const status = useJobStatus(jobId);
  const job = useJob(jobId, status.data);
  const remove = useDeleteJob();
  const navigate = useNavigate();
  const showToast = useToast();
  const [isConfirming, setIsConfirming] = useState(false);

  function handleDeleted() {
    showToast("Job deleted");
    navigate("/jobs");
  }

  const error = status.error ?? job.error;
  if (error) return <ErrorState error={error} onRetry={() => void Promise.all([status.refetch(), job.refetch()])} />;
  if (!status.data || !job.data) return <Loading />;

  const { title, company, location, created_at, minimum_years, requirements, text, is_shared, is_open } = job.data;
  const { ready_to_match } = status.data;
  return (
    <>
      <PageHeader
        title={title}
        intro={
          <span className="flex flex-wrap items-center gap-x-2.5 gap-y-1.5">
            <StatusBadge status={status.data.status} ready={ready_to_match} />
            {[company, location, `added ${formatDate(created_at)}`].filter(Boolean).join(" · ")}
          </span>
        }
      >
        {is_shared && is_open && ready_to_match && <ApplyLink job={{ id: jobId, title }} />}
        {is_open && ready_to_match && (
          <ButtonLink color="secondary" to={`/interviews/new?job=${jobId}`}>
            <MessagesSquare aria-hidden="true" />
            Practise for this job
          </ButtonLink>
        )}
        {!is_shared && (
          <Button color="dangerOutline" onClick={() => setIsConfirming(true)}>
            <Trash2 aria-hidden="true" />
            Delete
          </Button>
        )}
      </PageHeader>

      <div className="space-y-5">
        {!is_open && <Alert>This job is closed. You can still read your earlier reports and interviews, but not start new ones.</Alert>}
        <ProcessingNotice item={status.data} what="job" />
        <div className="grid items-start gap-5 lg:grid-cols-12">
          <div className="min-w-0 space-y-5 lg:col-span-8">
            {ready_to_match && <RequirementsCard requirements={requirements} minimumYears={minimum_years} />}
            <Card title="Job description">
              <p className="max-w-[75ch] wrap-anywhere whitespace-pre-wrap text-ink-2">{text}</p>
            </Card>
          </div>
          {ready_to_match && is_open && (
            <Card title="Compare with a resume" className="lg:col-span-4">
              <CompareForm jobId={jobId} />
            </Card>
          )}
        </div>
      </div>

      {isConfirming && (
        <ConfirmDialog
          title="Delete this job?" confirmLabel="Delete job" busy={remove.isPending} error={remove.error}
          onClose={() => setIsConfirming(false)}
          onConfirm={() => remove.mutate(jobId, { onSuccess: handleDeleted })}
        >
          <p>
            The job, its match reports and its interviews will be <strong>erased permanently</strong>. This cannot be
            undone.
          </p>
        </ConfirmDialog>
      )}
    </>
  );
}
