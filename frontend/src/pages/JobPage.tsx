import { useState } from "react";
import { useNavigate, useParams } from "react-router";
import { useDeleteJob, useJob, useJobStatus } from "../api/jobs";
import type { Requirement } from "../api/types";
import { CompareForm } from "../components/CompareForm";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { ProcessingNotice } from "../components/ProcessingNotice";
import { Badge, Button, Card, ErrorState, Loading, PageHeader, StatusBadge } from "../components/ui";
import { formatDate, plural } from "../utils/format";

export default function JobPage() {
  const { jobId = "" } = useParams();
  const status = useJobStatus(jobId);
  const job = useJob(jobId, status.data);
  const remove = useDeleteJob();
  const navigate = useNavigate();
  const [isConfirming, setIsConfirming] = useState(false);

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
          <span className="flex flex-wrap items-center gap-2">
            <StatusBadge status={status.data.status} ready={ready_to_match} />
            {[company, location, `added ${formatDate(created_at)}`].filter(Boolean).join(" · ")}
          </span>
        }
      >
        <Button color="secondary" onClick={() => setIsConfirming(true)}>
          Delete
        </Button>
      </PageHeader>

      <div className="space-y-6">
        <ProcessingNotice item={status.data} what="job" />
        {ready_to_match && (
          <>
            <Card title="Compare with a resume">
              <CompareForm jobId={jobId} />
            </Card>
            <Card title="What this job asks for">
              <p className="mb-5 text-slate-700">
                Minimum experience: {minimum_years === null ? "not stated" : plural(minimum_years, "year")}
              </p>
              <div className="grid gap-6 lg:grid-cols-2">
                <RequirementList title="Required" items={requirements.filter((item) => item.is_required)} />
                <RequirementList title="Preferred" items={requirements.filter((item) => !item.is_required)} />
              </div>
              {requirements.some((item) => item.assumed_required) && (
                <p className="mt-5 text-sm text-slate-600">
                  “Assumed required” means the job names the skill without saying whether it is required or only preferred.
                </p>
              )}
            </Card>
          </>
        )}
        <Card title="Job description">
          <p className="wrap-anywhere whitespace-pre-wrap text-slate-700">{text}</p>
        </Card>
      </div>

      {isConfirming && (
        <ConfirmDialog
          title="Delete this job?" confirmLabel="Delete job" busy={remove.isPending} error={remove.error}
          onClose={() => setIsConfirming(false)}
          onConfirm={() => remove.mutate(jobId, { onSuccess: () => navigate("/jobs") })}
        >
          <p>
            The job, its match reports and its interviews will disappear from your account. This only hides them: the data is{" "}
            <strong>not erased</strong> from the server yet, and there is no undo.
          </p>
        </ConfirmDialog>
      )}
    </>
  );
}

function RequirementList({ title, items }: { title: string; items: Requirement[] }) {
  return (
    <div>
      <h3 className="mb-2 font-semibold text-slate-900">
        {title} ({items.length})
      </h3>
      {items.length === 0 && <p className="text-sm text-slate-600">None found.</p>}
      <ul className="space-y-3">
        {items.map((item) => (
          <li key={item.name}>
            <span className="flex flex-wrap items-center gap-2 font-medium">
              {item.name}
              {item.assumed_required && <Badge tone="warning">Assumed required</Badge>}
            </span>
            {item.source && <p className="text-sm wrap-anywhere text-slate-600">“{item.source}”</p>}
          </li>
        ))}
      </ul>
    </div>
  );
}
