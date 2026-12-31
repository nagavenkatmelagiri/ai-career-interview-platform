import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { http } from "./client";
import type { MatchListItem, MatchReport, Page, SuggestedJobs } from "./types";

interface Pair {
  jobId: string;
  resumeId: string;
}

const reportUrl = ({ jobId, resumeId }: Pair) => `/jobs/${jobId}/match/${resumeId}/`;

async function fetchMatches(page: number, pageSize: number): Promise<Page<MatchListItem>> {
  return (await http.get<Page<MatchListItem>>("/matches/", { params: { page, page_size: pageSize } })).data;
}

export function useMatches(page = 1, pageSize = 10) {
  return useQuery({
    queryKey: ["matches", "list", page, pageSize],
    queryFn: () => fetchMatches(page, pageSize),
    placeholderData: keepPreviousData,
  });
}

/** Every match, for the skill gap page. The API sends at most 100 at a time. */
export function useAllMatches() {
  return useQuery({
    queryKey: ["matches", "all"],
    queryFn: async () => {
      const matches: MatchListItem[] = [];
      for (let page = 1; ; page++) {
        const { results, next } = await fetchMatches(page, 100);
        matches.push(...results);
        if (!next) return matches;
      }
    },
  });
}

export function useMatchReport(pair: Pair) {
  return useQuery({
    queryKey: ["matches", "report", pair.jobId, pair.resumeId],
    queryFn: async () => (await http.get<MatchReport>(reportUrl(pair))).data,
  });
}

/** Under "jobs", so that it loads again when an administrator changes one. */
export function useSuggestedJobs(resumeId: string) {
  return useQuery({
    queryKey: ["jobs", "suggested", resumeId],
    queryFn: async () => (await http.get<SuggestedJobs>(`/resumes/${resumeId}/suggested-jobs/`)).data,
  });
}

export function useCompare() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (pair: Pair) => (await http.post<MatchReport>(reportUrl(pair))).data,
    onSuccess: async (report, pair) => {
      queryClient.setQueryData(["matches", "report", pair.jobId, pair.resumeId], report);
      await queryClient.invalidateQueries({ queryKey: ["matches", "list"] });
      await queryClient.invalidateQueries({ queryKey: ["matches", "all"] });
    },
  });
}
