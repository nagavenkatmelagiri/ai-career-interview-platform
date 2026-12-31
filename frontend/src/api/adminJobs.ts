// The jobs that administrators share with everyone. The server refuses these requests from anybody else.
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { http } from "./client";
import { listStaleTime, pollInterval } from "./polling";
import type { Job, JobChanges, JobDetail, JobQuestion, NewJob, NewJobQuestion, Page } from "./types";

export function useAdminJobs(page = 1, pageSize = 10) {
  return useQuery({
    queryKey: ["admin-jobs", "list", page, pageSize],
    queryFn: async () => (await http.get<Page<Job>>("/admin/jobs/", { params: { page, page_size: pageSize } })).data,
    placeholderData: keepPreviousData,
    staleTime: listStaleTime,
    refetchInterval: ({ state }) => pollInterval(state.data?.results, state.dataUpdateCount, state.error),
  });
}

export function useAdminJob(id: string) {
  return useQuery({
    queryKey: ["admin-jobs", id],
    queryFn: async () => (await http.get<JobDetail>(`/admin/jobs/${id}/`)).data,
    refetchInterval: ({ state }) => pollInterval(state.data && [state.data], state.dataUpdateCount, state.error),
  });
}

export function useCreateAdminJob() {
  const refresh = useRefreshJobs();
  return useMutation({
    mutationFn: async (job: NewJob) => (await http.post<Job>("/admin/jobs/", job)).data,
    onSuccess: refresh,
  });
}

export function useUpdateAdminJob(id: string) {
  const queryClient = useQueryClient();
  const refresh = useRefreshJobs();
  return useMutation({
    mutationFn: async (changes: JobChanges) => (await http.patch<JobDetail>(`/admin/jobs/${id}/`, changes)).data,
    onSuccess: (job) => {
      queryClient.setQueryData(["admin-jobs", id], job);
      refresh();
    },
  });
}

export function useDeleteAdminJob() {
  const refresh = useRefreshJobs();
  return useMutation({
    mutationFn: async (id: string) => {
      await http.delete(`/admin/jobs/${id}/`);
    },
    onSuccess: refresh,
  });
}

/** Your own interview questions for a job. A job has at most 20, which is one page. */
export function useJobQuestions(jobId: string) {
  return useQuery({
    queryKey: ["admin-jobs", jobId, "questions"],
    queryFn: async () => (await http.get<Page<JobQuestion>>(`/admin/jobs/${jobId}/interview-questions/`)).data.results,
  });
}

/** Adds a question, or changes the one with this id. */
export function useSaveJobQuestion(jobId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, question }: { id?: string; question: NewJobQuestion }) => {
      if (id) await http.patch(`/admin/interview-questions/${id}/`, question);
      else await http.post(`/admin/jobs/${jobId}/interview-questions/`, question);
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin-jobs", jobId, "questions"] }),
  });
}

export function useDeleteJobQuestion(jobId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      await http.delete(`/admin/interview-questions/${id}/`);
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin-jobs", jobId, "questions"] }),
  });
}

/** Both lists change: the administrator's, and the one that everybody sees. */
function useRefreshJobs() {
  const queryClient = useQueryClient();
  return () => {
    void queryClient.invalidateQueries({ queryKey: ["admin-jobs", "list"] });
    void queryClient.invalidateQueries({ queryKey: ["jobs"] });
  };
}
