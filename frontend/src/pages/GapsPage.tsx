import { useState } from "react";
import { useAllMatches } from "../api/matches";
import type { MatchListItem } from "../api/types";
import { GapsChart } from "../components/charts";
import { SelectField } from "../components/Field";
import { Card, EmptyState, ErrorState, Loading, PageHeader, TextLink } from "../components/ui";
import { plural } from "../utils/format";
import { latestPerJob, summarizeGaps } from "../utils/gaps";

const CHART_SIZE = 10;

export default function GapsPage() {
  const matches = useAllMatches();
  return (
    <>
      <PageHeader title="Skill gaps" intro="Skills your matched jobs ask for that were not found in your resume." />
      {matches.error && <ErrorState error={matches.error} onRetry={() => void matches.refetch()} />}
      {matches.isPending && <Loading />}
      {matches.data?.length === 0 && (
        <EmptyState title="No matches yet">
          Gaps appear after you <TextLink to="/matches">compare a resume with a job</TextLink>.
        </EmptyState>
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
    <div className="space-y-6">
      <Card>
        <SelectField label="Show gaps for" value={chosen.length > 0 ? jobId : ""} onChange={(event) => setJobId(event.target.value)}>
          <option value="">All matched jobs</option>
          {jobs.map((match) => (
            <option key={match.job_id} value={match.job_id}>
              {match.company ? `${match.job_title}, ${match.company}` : match.job_title}
            </option>
          ))}
        </SelectField>
        <p role="status" className="mt-3 text-sm text-slate-600">
          Based on {plural(shown.length, "job")}, using the latest comparison for each. {plural(gaps.length, "gap")} found.
        </p>
      </Card>

      {gaps.length === 0 ? (
        <EmptyState title="No gaps found">Every recognised skill was found in the compared resume.</EmptyState>
      ) : (
        <>
          <Card title="Most common gaps">
            {shown.length < 2 ? (
              <EmptyState title="Not enough jobs for a chart">The chart appears when gaps from two or more jobs are shown.</EmptyState>
            ) : (
              <>
                <GapsChart gaps={gaps.slice(0, CHART_SIZE)} />
                {gaps.length > CHART_SIZE && (
                  <p className="mt-2 text-sm text-slate-600">The chart shows the first {CHART_SIZE}. The table has all of them.</p>
                )}
              </>
            )}
          </Card>
          <Card title="All gaps">
            <table className="w-full table-fixed text-left text-sm wrap-anywhere">
              <thead className="border-b border-slate-300 text-slate-600">
                <tr>
                  <th scope="col" className="w-2/5 py-2 pr-3 font-medium">Skill</th>
                  <th scope="col" className="py-2 pr-3 font-medium">Required by</th>
                  <th scope="col" className="py-2 font-medium">Preferred by</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 align-top">
                {gaps.map((gap) => (
                  <tr key={gap.key}>
                    <th scope="row" className="py-3 pr-3 font-medium text-slate-900">
                      {gap.skill}
                      {gap.relatedSkills.length > 0 && (
                        <p className="font-normal text-slate-600">You have something similar: {gap.relatedSkills.join(", ")}</p>
                      )}
                    </th>
                    <td className="py-3 pr-3"><JobLinks matches={gap.requiredBy} /></td>
                    <td className="py-3"><JobLinks matches={gap.preferredBy} /></td>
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
  if (matches.length === 0) return <span className="text-slate-600">None</span>;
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
