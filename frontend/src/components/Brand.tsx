/** The logo: a C whose dot is the point still to reach. `deep` is for the dark green panels. */
export function Brand({ deep = false }: { deep?: boolean }) {
  return (
    <span className="inline-flex items-center gap-2.5">
      <svg aria-hidden="true" viewBox="0 0 32 32" fill="none" className="size-7 shrink-0">
        <path d="M24.2 7.8a11.6 11.6 0 1 0 0 16.4" strokeWidth="5" strokeLinecap="round" className={deep ? "stroke-mint" : "stroke-pine"} />
        <circle cx="25.6" cy="16" r="3.4" className={deep ? "fill-amber" : "fill-copper"} />
      </svg>
      <span className={`font-display text-[19px] font-bold tracking-[-0.02em] ${deep ? "text-white" : "text-ink"}`}>CareerAI</span>
    </span>
  );
}
