import { BriefcaseBusiness } from "lucide-react";
import { useState } from "react";
import { useJobs } from "../api/jobs";
import { Badge, Card, EmptyState, ErrorState, LinkRow, Loading, PageHeader, Pagination } from "../components/ui";
import { formatDate } from "../utils/format";

const PAGE_SIZE = 10;

export default function JobsPage() {
  const [page, setPage] = useState(1);
  const jobs = useJobs(page, PAGE_SIZE);

  return (
    <>
      <PageHeader title="Jobs" intro="Open a job to see what it asks for and compare it with your resume." />
      <Card title="Open jobs">
        {jobs.error && <ErrorState error={jobs.error} onRetry={() => void jobs.refetch()} />}
        {jobs.isPending && <Loading />}
        {jobs.data?.count === 0 && <EmptyState title="No open jobs yet" icon={BriefcaseBusiness}>New jobs appear here as soon as they are added.</EmptyState>}
        {jobs.data && jobs.data.count > 0 && (
          <>
            <ul>
              {jobs.data.results.map((job) => (
                <LinkRow
                  key={job.id} to={`/jobs/${job.id}`} icon={BriefcaseBusiness} title={job.title}
                  detail={[job.company, job.location, `added ${formatDate(job.created_at)}`].filter(Boolean).join(" · ")}
                  side={!job.is_shared && <Badge>Only you can see this</Badge>}
                />
              ))}
            </ul>
            <Pagination page={page} pageSize={PAGE_SIZE} count={jobs.data.count} onChange={setPage} />
          </>
        )}
      </Card>
    </>
  );
}
