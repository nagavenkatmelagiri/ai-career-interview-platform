import { ChartNoAxesColumn, CircleCheck } from "lucide-react";
import { useState } from "react";
import { useAllMatches } from "../api/matches";
import type { MatchListItem } from "../api/types";
import { SelectField } from "../components/Field";
import { GapBars } from "../components/GapBars";
import { MatchTabs } from "../components/MatchTabs";
import { Card, EmptyState, ErrorState, Loading, PageHeader, TextLink } from "../components/ui";
import { plural } from "../utils/format";
import { latestPerJob, summarizeGaps } from "../utils/gaps";

const CHART_SIZE = 10;

export default function GapsPage() {
  const matches = useAllMatches();
  return (
    <>
      <PageHeader title="Skill gaps" intro="Skills your matched jobs ask for that were not found in your resume." />
      <MatchTabs />
      {matches.error && <ErrorState error={matches.error} onRetry={() => void matches.refetch()} />}
      {matches.isPending && <Loading />}
      {matches.data?.length === 0 && (
        <Card>
          <EmptyState title="No matches yet" icon={ChartNoAxesColumn}>
            Gaps appear after you <TextLink to="/matches">compare a resume with a job</TextLink>.
          </EmptyState>
        </Card>
      )}
      {matches.data && matches.data.length > 0 && <GapReport jobs={latestPerJob(matches.data)} />}
    </>
  );
}

function GapReport({ jobs }: { jobs: MatchListItem[] }) {
  const [jobId, setJobId] = useState("");
  // If the chosen job has disappeared, show all jobs again.
  const chosen = jobs.filter((match) => match.job_id === jobId);
  const shown = chosen.length > 0 ? chosen : jobs;
  const gaps = summarizeGaps(shown);

  return (
    <div className="space-y-5">
      <Card>
        <div className="max-w-md">
          <SelectField label="Show gaps for" value={chosen.length > 0 ? jobId : ""} onChange={(event) => setJobId(event.target.value)}>
            <option value="">All matched jobs</option>
            {jobs.map((match) => (
              <option key={match.job_id} value={match.job_id}>
                {match.company ? `${match.job_title}, ${match.company}` : match.job_title}
              </option>
            ))}
          </SelectField>
        </div>
        <p role="status" className="mt-3 text-sm text-ink-2">
          Based on {plural(shown.length, "job")}, using the latest comparison for each. {plural(gaps.length, "gap")} found.
        </p>
      </Card>

      {gaps.length === 0 ? (
        <Card>
          <EmptyState title="No gaps found" icon={CircleCheck}>Every recognised skill was found in the compared resume.</EmptyState>
        </Card>
      ) : (
        <>
          <Card title="Most common gaps">
            {shown.length < 2 ? (
              <EmptyState title="Not enough jobs for a chart">The chart appears when gaps from two or more jobs are shown.</EmptyState>
            ) : (
              <>
                <GapBars gaps={gaps.slice(0, CHART_SIZE)} jobCount={shown.length} />
                {gaps.length > CHART_SIZE && (
                  <p className="mt-3 text-sm text-ink-2">The chart shows the first {CHART_SIZE}. The table has all of them.</p>
                )}
              </>
            )}
          </Card>
          <Card title="All gaps">
            <table className="w-full table-fixed text-left text-sm wrap-anywhere">
              <thead className="border-b border-line text-[13px] text-ink-2">
                <tr>
                  <th scope="col" className="w-2/5 py-2 pr-3 font-semibold">Skill</th>
                  <th scope="col" className="py-2 pr-3 font-semibold">Required by</th>
                  <th scope="col" className="py-2 font-semibold">Preferred by</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line align-top">
                {gaps.map((gap) => (
                  <tr key={gap.key}>
                    <th scope="row" className="py-3.5 pr-3 font-semibold">
                      {gap.skill}
                      {gap.relatedSkills.length > 0 && (
                        <p className="font-normal text-ink-2">You have something similar: {gap.relatedSkills.join(", ")}</p>
                      )}
                    </th>
                    <td className="py-3.5 pr-3 text-ink-2"><JobLinks matches={gap.requiredBy} /></td>
                    <td className="py-3.5 text-ink-2"><JobLinks matches={gap.preferredBy} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        </>
      )}
    </div>
  );
}

function JobLinks({ matches }: { matches: MatchListItem[] }) {
  if (matches.length === 0) return <span className="text-ink-3">None</span>;
  return (
    <>
      {plural(matches.length, "job")}
      <ul>
        {matches.map((match) => (
          <li key={match.job_id}>
            <TextLink to={`/matches/${match.job_id}/${match.resume_id}`}>{match.job_title}</TextLink>
          </li>
        ))}
      </ul>
    </>
  );
}
