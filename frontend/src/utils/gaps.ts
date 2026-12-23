import type { MatchListItem } from "../api/types";

export interface GapSummary {
  key: string;
  skill: string;
  relatedSkills: string[];
  requiredBy: MatchListItem[];
  preferredBy: MatchListItem[];
}

/** Matches arrive newest first, so the first one for a job is its latest. */
export function latestPerJob(matches: MatchListItem[]): MatchListItem[] {
  const seen = new Set<string>();
  return matches.filter((match) => {
    if (seen.has(match.job_id)) return false;
    seen.add(match.job_id);
    return true;
  });
}

/** Count how many jobs ask for each missing skill, the most often required first. */
export function summarizeGaps(matches: MatchListItem[]): GapSummary[] {
  const summaries = new Map<string, GapSummary>();
  for (const match of matches) {
    for (const gap of match.gaps) {
      // "React or Angular" and "Angular or React" are the same choice.
      const key = [...gap.options].sort().join("|");
      const summary = summaries.get(key) ?? {
        key, skill: gap.skill, relatedSkills: [], requiredBy: [], preferredBy: [],
      };
      (gap.is_required ? summary.requiredBy : summary.preferredBy).push(match);
      summary.relatedSkills = [...new Set([...summary.relatedSkills, ...gap.related_skills_held])];
      summaries.set(key, summary);
    }
  }
  return [...summaries.values()].sort(
    (a, b) =>
      b.requiredBy.length - a.requiredBy.length ||
      b.preferredBy.length - a.preferredBy.length ||
      a.skill.localeCompare(b.skill),
  );
}
