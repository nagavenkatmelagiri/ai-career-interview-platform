import { useState } from "react";
import { useMatches } from "../api/matches";
import type { MatchListItem } from "../api/types";
import { PART_KEYS, PART_NAMES, ScoresChart } from "../components/charts";
import { CompareForm } from "../components/CompareForm";
import { Score } from "../components/Score";
import { Card, EmptyState, ErrorState, Loading, PageHeader, Pagination, TextLink } from "../components/ui";
import { formatDateTime, formatPoints } from "../utils/format";

const PAGE_SIZE = 10;

export default function HistoryPage() {
  const [page, setPage] = useState(1);
  const matches = useMatches(page, PAGE_SIZE);

  return (
    <>
      <PageHeader title="Match history" intro="Your latest comparison of each resume and job, newest first." />
      <div className="space-y-6">
        <Card title="New comparison">
          <CompareForm />
        </Card>
        {matches.error && <ErrorState error={matches.error} onRetry={() => void matches.refetch()} />}
        {matches.isPending && <Loading />}
        {matches.data?.count === 0 && (
          <EmptyState title="No matches yet">Compare a resume with a job to see it here.</EmptyState>
        )}
        {matches.data && matches.data.count > 0 && (
          <>
            <ScoresCard matches={matches.data.results} />
            <Card title={`All matches (${matches.data.count})`}>
              <ul className="divide-y divide-slate-200">
                {matches.data.results.map((match) => (
                  <MatchRow key={match.analysis_id} match={match} />
                ))}
              </ul>
              <Pagination page={page} pageSize={PAGE_SIZE} count={matches.data.count} onChange={setPage} />
            </Card>
          </>
        )}
      </div>
    </>
  );
}

function ScoresCard({ matches }: { matches: MatchListItem[] }) {
  const unscored = matches.filter((match) => match.overall_score === null).length;
  return (
    <Card title="Scores of the matches below">
      {matches.length - unscored < 2 ? (
        <EmptyState title="Not enough scores for a chart">The chart appears once two matches have a score.</EmptyState>
      ) : (
        <ScoresChart matches={matches} />
      )}
      <p className="mt-3 text-sm text-slate-600">
        Each bar is a different comparison, so differences do not mean progress.
        {unscored > 0 && ` Left out because they have no score: ${unscored}.`}
      </p>
    </Card>
  );
}

function MatchRow({ match }: { match: MatchListItem }) {
  return (
    <li className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 py-4">
      <div className="min-w-0">
        <TextLink to={`/matches/${match.job_id}/${match.resume_id}`}>
          {match.company ? `${match.job_title}, ${match.company}` : match.job_title}
        </TextLink>
        <p className="text-sm wrap-anywhere text-slate-600">
          {match.resume_name} · {formatDateTime(match.compared_at)}
        </p>
        <p className="text-sm text-slate-600">
          {PART_KEYS.map((key) => {
            const { points, maximum } = match.parts[key];
            return `${PART_NAMES[key]}: ${points === null ? "not assessed" : `${formatPoints(points)} of ${maximum}`}`;
          }).join(" · ")}
        </p>
      </div>
      <Score value={match.overall_score} />
    </li>
  );
}
