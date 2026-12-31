import { Send } from "lucide-react";
import { useState } from "react";
import { useApplications, useWithdraw } from "../api/applications";
import type { Application } from "../api/types";
import { ApplicationBadge } from "../components/ApplicationBadge";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { useToast } from "../components/toast-context";
import { Button, Card, EmptyState, ErrorState, Loading, PageHeader, Pagination, TextLink } from "../components/ui";
import { APPLICATION_STATUSES, formatDate } from "../utils/format";

const PAGE_SIZE = 10;

export default function ApplicationsPage() {
  const [page, setPage] = useState(1);
  const applications = useApplications(page, PAGE_SIZE);
  const withdraw = useWithdraw();
  const showToast = useToast();
  const [leaving, setLeaving] = useState<Application | null>(null);

  function handleWithdrawn() {
    showToast("Application withdrawn");
    setLeaving(null);
    if (page > 1 && applications.data?.results.length === 1) setPage(page - 1);
  }

  return (
    <>
      <PageHeader title="Applications" intro="The jobs you have applied for, newest first." />
      <Card>
        {applications.error && <ErrorState error={applications.error} onRetry={() => void applications.refetch()} />}
        {applications.isPending && <Loading />}
        {applications.data?.count === 0 && (
          <EmptyState title="No applications yet" icon={Send}>
            Open a resume to see the jobs that fit it, or <TextLink to="/jobs">look at all jobs</TextLink>.
          </EmptyState>
        )}
        {applications.data && applications.data.count > 0 && (
          <>
            <ul className="divide-y divide-line">
              {applications.data.results.map((item) => (
                <li key={item.id} className="flex flex-wrap items-center gap-x-4 gap-y-2.5 py-4 first:pt-0">
                  <div className="min-w-0 flex-1 basis-52">
                    <h2 className="wrap-anywhere">
                      <TextLink to={`/jobs/${item.job_id}`}>{item.company ? `${item.job_title}, ${item.company}` : item.job_title}</TextLink>
                    </h2>
                    <p className="text-[13px] wrap-anywhere text-ink-3">
                      Applied {formatDate(item.created_at)} with{" "}
                      <TextLink to={`/resumes/${item.resume_id}`}>{item.resume_name}</TextLink>
                    </p>
                  </div>
                  <ApplicationBadge status={item.status} names={APPLICATION_STATUSES} />
                  <Button
                    color="secondary" aria-label={`Withdraw from ${item.job_title}`}
                    onClick={() => {
                      withdraw.reset();
                      setLeaving(item);
                    }}
                  >
                    Withdraw
                  </Button>
                </li>
              ))}
            </ul>
            <Pagination page={page} pageSize={PAGE_SIZE} count={applications.data.count} onChange={setPage} />
          </>
        )}
      </Card>

      {leaving && (
        <ConfirmDialog
          title="Withdraw this application?" confirmLabel="Withdraw" busy={withdraw.isPending} error={withdraw.error}
          onClose={() => setLeaving(null)}
          onConfirm={() => withdraw.mutate(leaving.id, { onSuccess: handleWithdrawn })}
        >
          <p>
            Administrators will no longer see your application for <strong>{leaving.job_title}</strong> or the resume you
            sent with it. Your resume, match report and interviews stay.
          </p>
        </ConfirmDialog>
      )}
    </>
  );
}
