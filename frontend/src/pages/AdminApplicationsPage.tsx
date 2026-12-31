import { UsersRound } from "lucide-react";
import { useState } from "react";
import { useSearchParams } from "react-router";
import { useAdminJobs } from "../api/adminJobs";
import { useApplicants } from "../api/applications";
import type { Applicant, ApplicationStatus } from "../api/types";
import { ApplicationBadge } from "../components/ApplicationBadge";
import { SelectField } from "../components/Field";
import { Card, EmptyState, ErrorState, LinkRow, Loading, PageHeader, Pagination } from "../components/ui";
import { ADMIN_STATUSES, formatDate, interviewResult } from "../utils/format";

const PAGE_SIZE = 10;

/** Administrators only: who has applied. The job is part of the address, so a job's page can link here. */
export default function AdminApplicationsPage() {
  const [params, setParams] = useSearchParams();
  const job = params.get("job") ?? "";
  const [status, setStatus] = useState<ApplicationStatus | "">("");
  const [page, setPage] = useState(1);
  const jobs = useAdminJobs(1, 100);
  const applicants = useApplicants({ job, status }, page, PAGE_SIZE);

  return (
    <>
      <PageHeader title="Applicants" intro="People who applied for your jobs. Only administrators can see this page." />
      <Card>
        <div className="mb-3 grid gap-4 sm:max-w-xl sm:grid-cols-2">
          <SelectField
            label="Job" value={job}
            onChange={(event) => {
              setParams(event.target.value ? { job: event.target.value } : {}, { replace: true });
              setPage(1);
            }}
          >
            <option value="">Every job</option>
            {jobs.data?.results.map(({ id, title, company }) => (
              <option key={id} value={id}>{company ? `${title}, ${company}` : title}</option>
            ))}
          </SelectField>
          <SelectField
            label="Status" value={status}
            onChange={(event) => {
              setStatus(event.target.value as ApplicationStatus | "");
              setPage(1);
            }}
          >
            <option value="">Every status</option>
            {Object.entries(ADMIN_STATUSES).map(([value, name]) => <option key={value} value={value}>{name}</option>)}
          </SelectField>
        </div>
        {applicants.error && <ErrorState error={applicants.error} onRetry={() => void applicants.refetch()} />}
        {applicants.isPending && <Loading />}
        {applicants.data?.count === 0 && (
          <EmptyState title="No applicants" icon={UsersRound}>
            {job || status ? "Nobody fits this choice." : "People appear here after they apply for one of your jobs."}
          </EmptyState>
        )}
        {applicants.data && applicants.data.count > 0 && (
          <>
            <p className="text-sm text-ink-2">{job ? "Best match first." : "Newest first."}</p>
            <ul>
              {applicants.data.results.map((applicant) => <ApplicantRow key={applicant.id} applicant={applicant} />)}
            </ul>
            <Pagination page={page} pageSize={PAGE_SIZE} count={applicants.data.count} onChange={setPage} />
          </>
        )}
      </Card>
    </>
  );
}

function ApplicantRow({ applicant }: { applicant: Applicant }) {
  const { id, name, email, job_title, created_at, match_score, status } = applicant;
  return (
    <LinkRow
      to={`/admin/applications/${id}`} title={name || email}
      detail={
        <>
          <p>{[name && email, job_title, `applied ${formatDate(created_at)}`].filter(Boolean).join(" · ")}</p>
          <p>Match: {match_score === null ? "not assessed" : `${match_score} / 100`} · Practice interview: {interviewResult(applicant)}</p>
        </>
      }
      side={<ApplicationBadge status={status} names={ADMIN_STATUSES} />}
    />
  );
}
