import type { Points } from "../api/types";

interface ScoreProps {
  value: Points;
  large?: boolean;
  missing?: string;
}

/** Shows a score as a number out of 100. A missing score is words, never a zero. */
export function Score({ value, large = false, missing = "Not assessed" }: ScoreProps) {
  if (value === null) {
    return <span className={large ? "text-xl font-semibold text-slate-600" : "text-sm text-slate-600"}>{missing}</span>;
  }
  return (
    <span className="whitespace-nowrap">
      <span className={`font-bold text-slate-900 tabular-nums ${large ? "text-5xl" : "text-base"}`}>{value}</span>
      <span className={large ? "text-lg text-slate-600" : "text-sm text-slate-600"}> / 100</span>
    </span>
  );
}
