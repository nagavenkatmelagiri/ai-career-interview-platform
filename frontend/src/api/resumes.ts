import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { http } from "./client";
import { listStaleTime, pollInterval, pollOne } from "./polling";
import type { Page, Processing, Resume, ResumeDetail } from "./types";

export function useResumes(page = 1, pageSize = 10) {
  return useQuery({
    queryKey: ["resumes", "list", page, pageSize],
    queryFn: async () =>
      (await http.get<Page<Resume>>("/resumes/", { params: { page, page_size: pageSize } })).data,
    placeholderData: keepPreviousData,
    staleTime: listStaleTime,
    refetchInterval: ({ state }) => pollInterval(state.data?.results, state.dataUpdateCount, state.error),
  });
}

export function useResumeStatus(id: string) {
  return useQuery({
    queryKey: ["resumes", id, "status"],
    queryFn: async () => (await http.get<Processing>(`/resumes/${id}/status/`)).data,
    refetchInterval: pollOne,
  });
}

/** The status is part of the key, so the details load again each time it changes. */
export function useResume(id: string, status: Processing | undefined) {
  return useQuery({
    queryKey: ["resumes", id, "detail", status?.status, status?.ready_to_match],
    queryFn: async () => (await http.get<ResumeDetail>(`/resumes/${id}/`)).data,
    enabled: status !== undefined,
    placeholderData: keepPreviousData,
  });
}

export function useUploadResume() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (file: File) => {
      const form = new FormData();
      form.append("file", file);
      return (await http.post<Resume>("/resumes/", form, { timeout: 120_000 })).data;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["resumes", "list"] }),
  });
}

/** Repeats the step that failed. The answer is the new status, which starts the polling again. */
export function useRetryResume(id: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () => (await http.post<Processing>(`/resumes/${id}/retry/`)).data,
    onSuccess: (status) => {
      queryClient.setQueryData(["resumes", id, "status"], status);
      void queryClient.invalidateQueries({ queryKey: ["resumes", "list"] });
    },
  });
}

export function useDeleteResume() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      await http.delete(`/resumes/${id}/`);
    },
    onSuccess: (_, id) => {
      // Its reports and interviews are erased too. Nothing on this page needs to load again, as the page is being left.
      void queryClient.invalidateQueries({ queryKey: ["resumes", id], refetchType: "none" });
      void queryClient.invalidateQueries({ queryKey: ["matches"] });
      void queryClient.invalidateQueries({ queryKey: ["interviews"] });
      void queryClient.invalidateQueries({ queryKey: ["applications"] });
      void queryClient.invalidateQueries({ queryKey: ["resumes", "list"] });
    },
  });
}
