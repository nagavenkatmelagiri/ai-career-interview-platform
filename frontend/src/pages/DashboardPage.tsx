import type { ReactNode } from "react";
import { useProfile } from "../api/account";
import { useInterviews } from "../api/interviews";
import { useJobs } from "../api/jobs";
import { useMatches } from "../api/matches";
import { useResumes } from "../api/resumes";
import { CompareForm } from "../components/CompareForm";
import { InterviewStatusText } from "../components/InterviewStatusText";
import { Score } from "../components/Score";
import { Card, EmptyState, ErrorState, Loading, PageHeader, StatusBadge, TextLink } from "../components/ui";
import { formatDate } from "../utils/format";

const RECENT = 5;

/** The part of a list query that a dashboard card needs. */
interface CardQuery {
  data?: { count: number };
  error: Error | null;
  refetch: () => unknown;
}

export default function DashboardPage() {
  const profile = useProfile();
  const resumes = useResumes(1, RECENT);
  const jobs = useJobs(1, RECENT);
  const matches = useMatches(1, RECENT);
  const interviews = useInterviews(1, RECENT);
  const name = profile.data?.first_name;

  return (
    <>
      <PageHeader title="Dashboard" intro={name ? `Welcome back, ${name}.` : "Your resumes, jobs and match scores."} />
      <div className="grid items-start gap-6 lg:grid-cols-2">
        <RecentCard title="Recent matches" link="/matches" query={matches} empty="No matches yet" help="Compare a resume with a job to see your score.">
          {matches.data?.results.map((match) => (
            <Row key={match.analysis_id} detail={[match.company, formatDate(match.compared_at)].filter(Boolean).join(", ")}
              side={<Score value={match.overall_score} />}>
              <TextLink to={`/matches/${match.job_id}/${match.resume_id}`}>{match.job_title}</TextLink>
            </Row>
          ))}
        </RecentCard>
        <RecentCard title="Recent interviews" link="/interviews" query={interviews} empty="No interviews yet" help={<TextLink to="/interviews/new">Practise for a job</TextLink>}>
          {interviews.data?.results.map((interview) => (
            <Row key={interview.id} detail={[interview.company, formatDate(interview.created_at)].filter(Boolean).join(", ")}
              side={<InterviewStatusText interview={interview} />}>
              <TextLink to={`/interviews/${interview.id}`}>{interview.job_title}</TextLink>
            </Row>
          ))}
        </RecentCard>
        <Card title="Compare a resume with a job">
          <CompareForm />
        </Card>
        <RecentCard title="Resumes" link="/resumes" query={resumes} empty="No resumes yet" help={<TextLink to="/resumes">Upload your first resume</TextLink>}>
          {resumes.data?.results.map((resume) => (
            <Row key={resume.id} detail={formatDate(resume.created_at)}
              side={<StatusBadge status={resume.status} ready={resume.ready_to_match} />}>
              <TextLink to={`/resumes/${resume.id}`}>{resume.file_name}</TextLink>
            </Row>
          ))}
        </RecentCard>
        <RecentCard title="Jobs" link="/jobs" query={jobs} empty="No jobs yet" help={<TextLink to="/jobs">Add your first job</TextLink>}>
          {jobs.data?.results.map((job) => (
            <Row key={job.id} detail={job.company ?? formatDate(job.created_at)}
              side={<StatusBadge status={job.status} ready={job.ready_to_match} />}>
              <TextLink to={`/jobs/${job.id}`}>{job.title}</TextLink>
            </Row>
          ))}
        </RecentCard>
      </div>
    </>
  );
}

function RecentCard({ title, link, query, empty, help, children }: {
  title: string; link: string; query: CardQuery; empty: string; help: ReactNode; children: ReactNode;
}) {
  let content: ReactNode = <Loading />;
  if (query.data) {
    content = query.data.count === 0
      ? <EmptyState title={empty}>{help}</EmptyState>
      : <ul className="divide-y divide-slate-200">{children}</ul>;
  } else if (query.error) {
    content = <ErrorState error={query.error} onRetry={() => void query.refetch()} />;
  }
  const count = query.data?.count ?? 0;
  return (
    <Card title={count > 0 ? `${title} (${count})` : title} action={count > RECENT && <TextLink to={link}>See all</TextLink>}>
      {content}
    </Card>
  );
}

function Row({ detail, side, children }: { detail: string; side: ReactNode; children: ReactNode }) {
  return (
    <li className="flex items-center justify-between gap-4 py-3">
      <div className="min-w-0">
        <div className="wrap-anywhere">{children}</div>
        <p className="text-sm text-slate-600">{detail}</p>
      </div>
      {side}
    </li>
  );
}
