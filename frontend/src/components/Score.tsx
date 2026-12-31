import type { Points } from "../api/types";
import { Ring } from "./Meter";

/** A score as a number out of 100. A missing score is words, never a zero. */
export function Score({ value, missing = "Not assessed" }: { value: Points; missing?: string }) {
  if (value === null) return <span className="text-sm text-ink-2">{missing}</span>;
  return (
    <span className="whitespace-nowrap">
      <span className="font-display text-lg leading-none font-bold">{value}</span>
      <span className="text-[13px] text-ink-3"> / 100</span>
    </span>
  );
}

/** The large score of a report, with a ring around it. */
export function ScoreRing({ value, missing = "Not assessed" }: { value: Points; missing?: string }) {
  if (value === null) {
    return (
      <Ring value={0} size={184}>
        <span className="max-w-28 font-display text-lg leading-snug font-semibold text-ink-2">{missing}</span>
      </Ring>
    );
  }
  return (
    <Ring value={value} size={184}>
      <span className="font-display text-[44px] leading-none font-bold tracking-[-0.03em]">{value}</span>
      <span className="mt-1 text-[13px] text-ink-2"> / 100</span>
    </Ring>
  );
}
