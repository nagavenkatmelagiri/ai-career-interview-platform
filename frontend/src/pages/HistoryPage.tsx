import { GitCompareArrows } from "lucide-react";
import { useState } from "react";
import { useMatches } from "../api/matches";
import type { MatchListItem } from "../api/types";
import { CompareForm } from "../components/CompareForm";
import { MatchTabs } from "../components/MatchTabs";
import { Meter } from "../components/Meter";
import { Score } from "../components/Score";
import { Card, EmptyState, ErrorState, LinkRow, Loading, PageHeader, Pagination } from "../components/ui";
import { formatDateTime, formatPoints, PART_KEYS, PART_NAMES } from "../utils/format";

const PAGE_SIZE = 10;

export default function HistoryPage() {
  const [page, setPage] = useState(1);
  const matches = useMatches(page, PAGE_SIZE);

  return (
    <>
      <PageHeader title="Matches" intro="Your latest comparison of each resume and job, newest first." />
      <MatchTabs />
      <div className="grid items-start gap-5 lg:grid-cols-12">
        <Card title="New comparison" className="lg:col-span-4">
          <CompareForm />
        </Card>
        <Card title={matches.data?.count ? `All matches (${matches.data.count})` : "All matches"} className="lg:col-span-8">
          {matches.error && <ErrorState error={matches.error} onRetry={() => void matches.refetch()} />}
          {matches.isPending && <Loading />}
          {matches.data?.count === 0 && (
            <EmptyState title="No matches yet" icon={GitCompareArrows}>Compare a resume with a job to see it here.</EmptyState>
          )}
          {matches.data && matches.data.count > 0 && (
            <>
              <ul>
                {matches.data.results.map((match) => (
                  <MatchRow key={match.analysis_id} match={match} />
                ))}
              </ul>
              <p className="mt-3 text-[13px] text-ink-2">Each score is for a different resume or job, so differences do not mean progress.</p>
              <Pagination page={page} pageSize={PAGE_SIZE} count={matches.data.count} onChange={setPage} />
            </>
          )}
        </Card>
      </div>
    </>
  );
}

function MatchRow({ match }: { match: MatchListItem }) {
  return (
    <LinkRow
      to={`/matches/${match.job_id}/${match.resume_id}`}
      title={match.company ? `${match.job_title}, ${match.company}` : match.job_title}
      detail={
        <>
          <p>{match.resume_name} · {formatDateTime(match.compared_at)}</p>
          <p>
            {PART_KEYS.map((key) => {
              const { points, maximum } = match.parts[key];
              return `${PART_NAMES[key]}: ${points === null ? "not assessed" : `${formatPoints(points)} of ${maximum}`}`;
            }).join(" · ")}
          </p>
        </>
      }
      side={
        <span className="flex w-full flex-col gap-2 sm:w-36 sm:items-end">
          <Score value={match.overall_score} />
          {match.overall_score !== null && <span className="w-full"><Meter value={match.overall_score} /></span>}
        </span>
      }
    />
  );
}
