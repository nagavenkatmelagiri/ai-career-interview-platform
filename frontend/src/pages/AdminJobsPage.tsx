import { ClipboardList } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router";
import { useAdminJobs, useCreateAdminJob } from "../api/adminJobs";
import { JobForm } from "../components/JobForm";
import { Badge, Card, EmptyState, ErrorState, LinkRow, Loading, PageHeader, Pagination, StatusBadge } from "../components/ui";
import { formatDate } from "../utils/format";

const PAGE_SIZE = 10;

/** Administrators only: every shared job, open or closed. */
export default function AdminJobsPage() {
  const [page, setPage] = useState(1);
  const jobs = useAdminJobs(page, PAGE_SIZE);
  const create = useCreateAdminJob();
  const navigate = useNavigate();

  return (
    <>
      <PageHeader title="Manage jobs" intro="Every user can see the open jobs. Only administrators can see this page." />
      <div className="grid items-start gap-5 lg:grid-cols-12">
        <Card title="Add a job" className="lg:col-span-5">
          <JobForm
            submitLabel="Add job" busy={create.isPending} error={create.error}
            onSubmit={(job, showErrors) =>
              create.mutate(job, { onSuccess: ({ id }) => navigate(`/admin/jobs/${id}`), onError: showErrors })
            }
          />
        </Card>
        <Card title="All jobs" className="lg:col-span-7">
          {jobs.error && <ErrorState error={jobs.error} onRetry={() => void jobs.refetch()} />}
          {jobs.isPending && <Loading />}
          {jobs.data?.count === 0 && <EmptyState title="No jobs yet" icon={ClipboardList}>The first job you add appears here.</EmptyState>}
          {jobs.data && jobs.data.count > 0 && (
            <>
              <ul>
                {jobs.data.results.map((job) => (
                  <LinkRow
                    key={job.id} to={`/admin/jobs/${job.id}`} icon={ClipboardList} title={job.title}
                    detail={[job.company, job.location, `added ${formatDate(job.created_at)}`].filter(Boolean).join(" · ")}
                    side={job.is_open ? <StatusBadge status={job.status} ready={job.ready_to_match} /> : <Badge>Closed</Badge>}
                  />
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
