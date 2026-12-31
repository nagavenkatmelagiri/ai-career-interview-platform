import { Send } from "lucide-react";
import { useAllApplications } from "../api/applications";
import { APPLICATION_STATUSES } from "../utils/format";
import { ApplicationBadge } from "./ApplicationBadge";
import { ButtonLink } from "./ui";

/** Opens the apply page, or shows the status once the person has applied. */
export function ApplyLink({ job, resumeId, color }: {
  job: { id: string; title: string }; resumeId?: string; color?: "primary" | "secondary";
}) {
  const applications = useAllApplications();
  if (applications.isPending) return null; // Otherwise "Apply" would flash for somebody who has applied.
  const application = applications.data?.find((item) => item.job_id === job.id);
  if (application) {
    return (
      <span className="inline-flex min-h-11 items-center">
        <ApplicationBadge status={application.status} names={APPLICATION_STATUSES} />
      </span>
    );
  }
  return (
    <ButtonLink color={color} to={`/jobs/${job.id}/apply${resumeId ? `?resume=${resumeId}` : ""}`}>
      <Send aria-hidden="true" />
      <span>Apply <span className="sr-only">for {job.title}</span></span>
    </ButtonLink>
  );
}
