// Bars and rings. They are hidden from screen readers, because the same number is always next to them as text.
import type { ReactNode } from "react";

/** A bar that is `value` out of `maximum` full. */
export function Meter({ value, maximum = 100, className = "h-2" }: { value: number; maximum?: number; className?: string }) {
  const percent = maximum > 0 ? Math.min(100, Math.max(0, (value / maximum) * 100)) : 0;
  return (
    <span aria-hidden="true" className={`block overflow-hidden rounded-full bg-track ${className}`}>
      <span className="block h-full origin-left animate-grow rounded-r-full bg-pine transition-[width] duration-500" style={{ width: `${percent}%` }} />
    </span>
  );
}

/** A ring around a score out of 100. `deep` is for the dark green panels. */
export function Ring({ value, size, deep = false, children }: { value: number; size: number; deep?: boolean; children: ReactNode }) {
  const filled = Math.min(100, Math.max(0, value));
  return (
    <div className="relative shrink-0" style={{ width: size, height: size }}>
      <svg aria-hidden="true" viewBox="0 0 100 100" fill="none" className="size-full -rotate-90">
        <circle cx="50" cy="50" r="45" strokeWidth="8" className={deep ? "stroke-deep-track" : "stroke-track"} />
        {filled > 0 && (
          <circle
            cx="50" cy="50" r="45" strokeWidth="8" strokeLinecap="round" pathLength="100" strokeDasharray={`${filled} 100`}
            className={`animate-ring ${deep ? "stroke-mint" : "stroke-pine"}`}
          />
        )}
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center text-center">{children}</div>
    </div>
  );
}

/** One block for each job: dark if it requires the skill, pale if it prefers it, grey if it does not ask. */
export function GapBlocks({ required, preferred, total }: { required: number; preferred: number; total: number }) {
  const MOST_BLOCKS = 12;
  if (total > MOST_BLOCKS) {
    const share = (count: number) => ({ width: `${(count / total) * 100}%` });
    return (
      <span aria-hidden="true" className="flex h-4 origin-left animate-grow gap-0.75 overflow-hidden rounded-[3px] bg-track">
        {required > 0 && <span className="bg-copper" style={share(required)} />}
        {preferred > 0 && <span className="bg-copper-pale" style={share(preferred)} />}
      </span>
    );
  }
  return (
    <span aria-hidden="true" className="flex origin-left animate-grow gap-0.75">
      {Array.from({ length: total }, (_, index) => (
        <span
          key={index}
          className={`h-4 flex-1 rounded-[3px] ${index < required ? "bg-copper" : index < required + preferred ? "bg-copper-pale" : "bg-track"}`}
        />
      ))}
    </span>
  );
}

export function GapLegend() {
  return (
    <p aria-hidden="true" className="flex flex-wrap gap-x-4.5 gap-y-1.5 text-[13px] text-ink-2">
      <span className="inline-flex items-center gap-1.75"><span className="size-3 rounded-[3px] bg-copper" />Jobs that require it</span>
      <span className="inline-flex items-center gap-1.75"><span className="size-3 rounded-[3px] bg-copper-pale" />Jobs that prefer it</span>
    </p>
  );
}
