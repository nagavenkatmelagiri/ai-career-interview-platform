// Every chart is hidden from screen readers, because the page shows the same numbers as text or a table.
// Blue and orange stay different for colour-blind readers, and each series also has a label.
import type { ReactNode } from "react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { MatchListItem, ScoreParts } from "../api/types";
import type { GapSummary } from "../utils/gaps";
import { formatDate } from "../utils/format";

const BLUE = "#1d4ed8";
const ORANGE = "#c2410c";
const PALE = "#e2e8f0";
const OUTLINE = "#64748b";
const TICK = { fontSize: 12, fill: "#334155" };

function ChartFrame({ height, children }: { height: number; children: ReactNode }) {
  return (
    <div aria-hidden="true" className="w-full" style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        {children}
      </ResponsiveContainer>
    </div>
  );
}

// Dark text is easier to read than text in the colour of the bar.
const legendText = (name: ReactNode) => <span className="text-sm text-slate-700">{name}</span>;

const shorten = (text: string, length: number) => (text.length > length ? `${text.slice(0, length - 1)}…` : text);

export const PART_NAMES: Record<keyof ScoreParts, string> = {
  technical: "Technical skills",
  experience: "Experience",
  soft: "Soft skills",
};
export const PART_KEYS: (keyof ScoreParts)[] = ["technical", "experience", "soft"];

/** Points earned and points missed. Parts that were not assessed are left out. */
export function ScorePartsChart({ parts }: { parts: ScoreParts }) {
  const data = PART_KEYS.flatMap((key) => {
    const { points, maximum } = parts[key];
    if (points === null || maximum === null) return [];
    return [{ name: PART_NAMES[key], earned: points, missed: Number((maximum - points).toFixed(2)) }];
  });
  if (data.length === 0) return null;
  return (
    <ChartFrame height={data.length * 52 + 70}>
      <BarChart data={data} layout="vertical" accessibilityLayer={false} margin={{ left: 0, right: 16 }}>
        <XAxis type="number" tick={TICK} />
        <YAxis type="category" dataKey="name" width={110} tick={TICK} />
        <Tooltip />
        <Legend itemSorter={null} formatter={legendText} />
        <Bar dataKey="earned" name="Points earned" stackId="points" fill={BLUE} isAnimationActive={false} />
        <Bar dataKey="missed" name="Points missed" stackId="points" fill={PALE} stroke={OUTLINE} isAnimationActive={false} />
      </BarChart>
    </ChartFrame>
  );
}

/** Separate bars, not a line: the scores belong to different jobs and do not show progress. */
export function ScoresChart({ matches }: { matches: MatchListItem[] }) {
  const data = matches
    .filter((match) => match.overall_score !== null)
    .map((match) => ({
      id: match.analysis_id,
      label: shorten(match.job_title, 16),
      title: `${match.job_title}, ${formatDate(match.compared_at)}`,
      score: match.overall_score,
    }));
  return (
    <ChartFrame height={260}>
      <BarChart data={data} accessibilityLayer={false} margin={{ left: -16, right: 8, bottom: 24 }}>
        <CartesianGrid vertical={false} stroke="#e2e8f0" />
        <XAxis
          dataKey="id"
          tickFormatter={(id: string) => data.find((item) => item.id === id)?.label ?? ""}
          tick={TICK}
          interval={0}
          angle={-25}
          textAnchor="end"
          height={60}
        />
        <YAxis domain={[0, 100]} tick={TICK} />
        <Tooltip labelFormatter={(id) => data.find((item) => item.id === id)?.title ?? ""} />
        <Bar dataKey="score" name="Score out of 100" fill={BLUE} maxBarSize={56} isAnimationActive={false} />
      </BarChart>
    </ChartFrame>
  );
}

export function GapsChart({ gaps }: { gaps: GapSummary[] }) {
  const data = gaps.map((gap) => ({
    name: shorten(gap.skill, 24),
    required: gap.requiredBy.length,
    preferred: gap.preferredBy.length,
  }));
  return (
    <ChartFrame height={data.length * 36 + 70}>
      <BarChart data={data} layout="vertical" accessibilityLayer={false} margin={{ left: 0, right: 16 }}>
        <XAxis type="number" allowDecimals={false} tick={TICK} />
        <YAxis type="category" dataKey="name" width={130} tick={TICK} interval={0} />
        <Tooltip />
        <Legend itemSorter={null} formatter={legendText} />
        <Bar dataKey="required" name="Jobs that require it" stackId="jobs" fill={BLUE} isAnimationActive={false} />
        <Bar dataKey="preferred" name="Jobs that prefer it" stackId="jobs" fill={ORANGE} isAnimationActive={false} />
      </BarChart>
    </ChartFrame>
  );
}
