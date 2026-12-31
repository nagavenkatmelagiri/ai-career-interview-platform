import type { GapSummary } from "../utils/gaps";
import { GapBlocks, GapLegend } from "./Meter";

/** How many of the compared jobs ask for each missing skill, with one block for each job. */
export function GapBars({ gaps, jobCount }: { gaps: GapSummary[]; jobCount: number }) {
  return (
    <>
      <ul className="space-y-1.5">
        {gaps.map(({ key, skill, requiredBy, preferredBy }) => (
          <li key={key} className="grid min-h-8 grid-cols-[minmax(0,8.5rem)_minmax(0,1fr)_auto] items-center gap-3">
            <span className="text-sm font-medium wrap-anywhere">{skill}</span>
            <GapBlocks required={requiredBy.length} preferred={preferredBy.length} total={jobCount} />
            <span className="min-w-12 text-right text-[13px] whitespace-nowrap text-ink-2">
              {requiredBy.length + preferredBy.length} of {jobCount}
              <span className="sr-only">
                {" "}jobs, required by {requiredBy.length} and preferred by {preferredBy.length}
              </span>
            </span>
          </li>
        ))}
      </ul>
      <div className="mt-4">
        <GapLegend />
      </div>
    </>
  );
}
