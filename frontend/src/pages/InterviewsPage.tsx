import { MessagesSquare, Plus } from "lucide-react";
import { useState } from "react";
import { useInterviews } from "../api/interviews";
import type { InterviewListItem } from "../api/types";
import { InterviewStatusText } from "../components/InterviewStatusText";
import { ButtonLink, Card, EmptyState, ErrorState, LinkRow, Loading, PageHeader, Pagination, TextLink } from "../components/ui";
import { formatDateTime, INTERVIEW_TYPES } from "../utils/format";

const PAGE_SIZE = 10;

export default function InterviewsPage() {
  const [page, setPage] = useState(1);
  const interviews = useInterviews(page, PAGE_SIZE);

  return (
    <>
      <PageHeader title="Interviews" intro="Practise with questions based on your resume and a job.">
        <ButtonLink to="/interviews/new"><Plus aria-hidden="true" />New interview</ButtonLink>
      </PageHeader>
      <Card title="Your interviews">
        {interviews.error && <ErrorState error={interviews.error} onRetry={() => void interviews.refetch()} />}
        {interviews.isPending && <Loading />}
        {interviews.data?.count === 0 && (
          <EmptyState title="No interviews yet" icon={MessagesSquare}>
            <TextLink to="/interviews/new">Start your first interview</TextLink>
          </EmptyState>
        )}
        {interviews.data && interviews.data.count > 0 && (
          <>
            <ul>
              {interviews.data.results.map((interview) => (
                <InterviewRow key={interview.id} interview={interview} />
              ))}
            </ul>
            <p className="mt-3 text-[13px] text-ink-2">
              Every interview has different questions, so a higher score does not prove progress.
            </p>
            <Pagination page={page} pageSize={PAGE_SIZE} count={interviews.data.count} onChange={setPage} />
          </>
        )}
      </Card>
    </>
  );
}

function InterviewRow({ interview }: { interview: InterviewListItem }) {
  return (
    <LinkRow
      to={`/interviews/${interview.id}`} icon={MessagesSquare}
      title={interview.company ? `${interview.job_title}, ${interview.company}` : interview.job_title}
      detail={[
        INTERVIEW_TYPES[interview.interview_type], `${interview.answered_count} of ${interview.question_count} answered`,
        interview.resume_name, formatDateTime(interview.created_at),
      ].join(" · ")}
      side={<InterviewStatusText interview={interview} />}
    />
  );
}
