import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { http } from "./client";
import { listStaleTime, pollInterval, pollOne } from "./polling";
import type { Job, JobDetail, NewJob, Page, Processing } from "./types";

export function useJobs(page = 1, pageSize = 10) {
  return useQuery({
    queryKey: ["jobs", "list", page, pageSize],
    queryFn: async () => (await http.get<Page<Job>>("/jobs/", { params: { page, page_size: pageSize } })).data,
    placeholderData: keepPreviousData,
    staleTime: listStaleTime,
    refetchInterval: ({ state }) => pollInterval(state.data?.results, state.dataUpdateCount, state.error),
  });
}

export function useJobStatus(id: string) {
  return useQuery({
    queryKey: ["jobs", id, "status"],
    queryFn: async () => (await http.get<Processing>(`/jobs/${id}/status/`)).data,
    refetchInterval: pollOne,
  });
}

/** The status is part of the key, so the details load again each time it changes. */
export function useJob(id: string, status: Processing | undefined) {
  return useQuery({
    queryKey: ["jobs", id, "detail", status?.status, status?.ready_to_match],
    queryFn: async () => (await http.get<JobDetail>(`/jobs/${id}/`)).data,
    enabled: status !== undefined,
    placeholderData: keepPreviousData,
  });
}

export function useCreateJob() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (job: NewJob) => (await http.post<Job>("/jobs/", job)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["jobs", "list"] }),
  });
}

export function useDeleteJob() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      await http.delete(`/jobs/${id}/`);
    },
    onSuccess: (_, id) => {
      // Its reports and interviews are hidden too. Nothing on this page needs to load again, as the page is being left.
      void queryClient.invalidateQueries({ queryKey: ["jobs", id], refetchType: "none" });
      void queryClient.invalidateQueries({ queryKey: ["matches"] });
      void queryClient.invalidateQueries({ queryKey: ["interviews"] });
      void queryClient.invalidateQueries({ queryKey: ["jobs", "list"] });
    },
  });
}
