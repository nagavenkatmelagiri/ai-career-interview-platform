import { CalendarClock, Trash2 } from "lucide-react";
import { useState } from "react";
import { useNavigate, useParams } from "react-router";
import { useDeleteJob, useJob, useJobStatus } from "../api/jobs";
import type { Requirement } from "../api/types";
import { CompareForm } from "../components/CompareForm";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { ProcessingNotice } from "../components/ProcessingNotice";
import { useToast } from "../components/toast-context";
import { Badge, Button, Card, ErrorState, Loading, PageHeader, StatusBadge } from "../components/ui";
import { formatDate, plural } from "../utils/format";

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

  const { title, company, location, created_at, minimum_years, requirements, text } = job.data;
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
        <Button color="dangerOutline" onClick={() => setIsConfirming(true)}>
          <Trash2 aria-hidden="true" />
          Delete
        </Button>
      </PageHeader>

      <div className="space-y-5">
        <ProcessingNotice item={status.data} what="job" />
        <div className="grid items-start gap-5 lg:grid-cols-12">
          <div className="min-w-0 space-y-5 lg:col-span-8">
            {ready_to_match && <RequirementsCard requirements={requirements} minimumYears={minimum_years} />}
            <Card title="Job description">
              <p className="max-w-[75ch] wrap-anywhere whitespace-pre-wrap text-ink-2">{text}</p>
            </Card>
          </div>
          {ready_to_match && (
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

function RequirementsCard({ requirements, minimumYears }: { requirements: Requirement[]; minimumYears: number | null }) {
  return (
    <Card title="What this job asks for">
      <p className="mb-5 flex items-center gap-2 text-ink-2">
        <CalendarClock aria-hidden="true" className="size-4.5 shrink-0 text-ink-3" />
        <span>Minimum experience: {minimumYears === null ? "not stated" : plural(minimumYears, "year")}</span>
      </p>
      <div className="grid items-start gap-x-8 gap-y-6 md:grid-cols-2">
        <RequirementList title="Required" items={requirements.filter((item) => item.is_required)} />
        <RequirementList title="Preferred" items={requirements.filter((item) => !item.is_required)} />
      </div>
      {requirements.some((item) => item.assumed_required) && (
        <p className="mt-5 text-[13px] text-ink-2">
          “Assumed required” means the job names the skill without saying whether it is required or only preferred.
        </p>
      )}
    </Card>
  );
}

function RequirementList({ title, items }: { title: string; items: Requirement[] }) {
  return (
    <div className="min-w-0">
      <h3 className="border-b border-line pb-2 font-semibold">
        {title} ({items.length})
      </h3>
      {items.length === 0 && <p className="py-3 text-sm text-ink-2">None found.</p>}
      <ul className="divide-y divide-line">
        {items.map((item) => (
          <li key={item.name} className="py-3">
            <span className="flex flex-wrap items-center gap-2 font-medium">
              {item.name}
              {item.assumed_required && <Badge tone="warning">Assumed required</Badge>}
            </span>
            {item.source && <p className="mt-0.5 text-sm wrap-anywhere text-ink-2">“{item.source}”</p>}
          </li>
        ))}
      </ul>
    </div>
  );
}
