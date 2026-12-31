import type { MatchListItem, Points } from "../api/types";

/** The average of the scores that exist, with at most two decimals. A missing score is left out, never counted as zero. */
export function average(scores: Points[]): Points {
  const known = scores.filter((score) => score !== null);
  if (known.length === 0) return null;
  return Number((known.reduce((sum, score) => sum + score, 0) / known.length).toFixed(2));
}

export function bestMatch(matches: MatchListItem[]): MatchListItem | null {
  return matches.reduce<MatchListItem | null>(
    (best, match) => (match.overall_score !== null && match.overall_score > (best?.overall_score ?? -1) ? match : best),
    null,
  );
}

/** How many skills there are in each category, the largest first. */
export function countByCategory(skills: { category: string }[]): [category: string, count: number][] {
  const counts = new Map<string, number>();
  for (const { category } of skills) counts.set(category, (counts.get(category) ?? 0) + 1);
  return [...counts].sort((a, b) => b[1] - a[1]);
}
