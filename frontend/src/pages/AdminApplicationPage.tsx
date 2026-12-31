import type { ReactNode } from "react";
import { useParams } from "react-router";
import { useApplicant, useDecide } from "../api/applications";
import type { ApplicationStatus } from "../api/types";
import { ApplicationBadge } from "../components/ApplicationBadge";
import { PersonCards, SkillsCard, WorkCards } from "../components/ResumeCards";
import { ResumeOverview } from "../components/ResumeOverview";
import { Score } from "../components/Score";
import { useToast } from "../components/toast-context";
import { Badge, Button, Card, ErrorState, Loading, PageHeader, TextLink, type Tone } from "../components/ui";
import { ADMIN_STATUSES, formatDate, interviewResult } from "../utils/format";

const DECISIONS: { status: ApplicationStatus; label: string; done: string }[] = [
  { status: "SHORTLISTED", label: "Shortlist", done: "Applicant shortlisted" },
  { status: "REJECTED", label: "Reject", done: "Applicant rejected" },
  { status: "APPLIED", label: "Undo the decision", done: "Decision undone" },
];

/** Administrators only: one applicant with the resume they sent. */
export default function AdminApplicationPage() {
  const { applicationId = "" } = useParams();
  const applicant = useApplicant(applicationId);
  const decide = useDecide(applicationId);
  const showToast = useToast();

  if (applicant.error) return <ErrorState error={applicant.error} onRetry={() => void applicant.refetch()} />;
  if (!applicant.data) return <Loading />;

  const { name, email, status, created_at, job_id, job_title, match_score, matched_skills, missing_required, resume } = applicant.data;
  return (
    <>
      <PageHeader
        title={name || email} back={{ to: `/admin/applications?job=${job_id}`, label: "Applicants" }}
        intro={
          <span className="flex flex-wrap items-center gap-x-2.5 gap-y-1.5">
            <ApplicationBadge status={status} names={ADMIN_STATUSES} />
            <span className="wrap-anywhere">
              {name && `${email} · `}applied {formatDate(created_at)} for <TextLink to={`/admin/jobs/${job_id}`}>{job_title}</TextLink>
            </span>
          </span>
        }
      >
        {DECISIONS.filter((decision) => decision.status !== status).map((decision) => (
          <Button
            key={decision.status} color={decision.status === "SHORTLISTED" ? "primary" : "secondary"}
            busy={decide.isPending && decide.variables === decision.status}
            onClick={() => !decide.isPending && decide.mutate(decision.status, { onSuccess: () => showToast(decision.done) })}
          >
            {decision.label}
          </Button>
        ))}
      </PageHeader>

      <div className="space-y-5">
        {decide.error && <ErrorState error={decide.error} />}
        <div className="grid items-start gap-5 lg:grid-cols-12">
          <div className="min-w-0 space-y-5 lg:col-span-8">
            <Card title="Fit for the job">
              <dl className="grid gap-x-8 gap-y-4 sm:grid-cols-2">
                <Fact label="Match score"><Score value={match_score} /></Fact>
                <Fact label="Latest practice interview"><span className="font-semibold">{interviewResult(applicant.data)}</span></Fact>
                <Fact label="Asked for and found"><Skills names={matched_skills} tone="success" /></Fact>
                <Fact label="Required, not found"><Skills names={missing_required} tone="warning" /></Fact>
              </dl>
              <p className="mt-4 text-[13px] text-ink-2">
                The scores come from fixed rules and a practice tool. Read the resume before you decide.
              </p>
            </Card>
            {resume.parsed_data && <ResumeOverview data={resume.parsed_data} skills={resume.skills} />}
            <SkillsCard skills={resume.skills} />
            {resume.parsed_data && <WorkCards data={resume.parsed_data} />}
          </div>
          <div className="min-w-0 space-y-5 lg:col-span-4">
            {resume.parsed_data && <PersonCards data={resume.parsed_data} />}
          </div>
        </div>
      </div>
    </>
  );
}

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="min-w-0">
      <dt className="mb-1 text-[13px] text-ink-3">{label}</dt>
      <dd>{children}</dd>
    </div>
  );
}

function Skills({ names, tone }: { names: string[]; tone: Tone }) {
  if (names.length === 0) return <span className="font-semibold">None</span>;
  return (
    <ul className="flex flex-wrap gap-1.5">
      {names.map((name) => <li key={name}><Badge tone={tone}>{name}</Badge></li>)}
    </ul>
  );
}
