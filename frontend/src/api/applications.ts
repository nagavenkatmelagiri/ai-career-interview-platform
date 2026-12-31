import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { http } from "./client";
import type { Applicant, ApplicantDetail, Application, ApplicationStatus, Page } from "./types";

async function fetchApplications(page: number, pageSize: number): Promise<Page<Application>> {
  return (await http.get<Page<Application>>("/applications/", { params: { page, page_size: pageSize } })).data;
}

export function useApplications(page = 1, pageSize = 10) {
  return useQuery({
    queryKey: ["applications", "list", page, pageSize],
    queryFn: () => fetchApplications(page, pageSize),
    placeholderData: keepPreviousData,
  });
}

/** Every application, to show on a job whether the person has applied. The API sends at most 100 at a time. */
export function useAllApplications() {
  return useQuery({
    queryKey: ["applications", "all"],
    queryFn: async () => {
      const applications: Application[] = [];
      for (let page = 1; ; page++) {
        const { results, next } = await fetchApplications(page, 100);
        applications.push(...results);
        if (!next) return applications;
      }
    },
  });
}

export function useApply() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ jobId, resumeId }: { jobId: string; resumeId: string }) =>
      (await http.post<Application>("/applications/", { job_id: jobId, resume_id: resumeId })).data,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["matches"] }); // Applying also saves a comparison.
      return queryClient.invalidateQueries({ queryKey: ["applications"] });
    },
  });
}

export function useWithdraw() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      await http.delete(`/applications/${id}/`);
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["applications"] }),
  });
}

// --- Administrators. The server refuses these requests from anybody else. ---

export function useApplicants(filters: { job: string; status: ApplicationStatus | "" }, page = 1, pageSize = 10) {
  return useQuery({
    queryKey: ["admin-applications", "list", filters, page, pageSize],
    queryFn: async () =>
      (await http.get<Page<Applicant>>("/admin/applications/", {
        params: { job: filters.job || undefined, status: filters.status || undefined, page, page_size: pageSize },
      })).data,
    placeholderData: keepPreviousData,
  });
}

export function useApplicant(id: string) {
  return useQuery({
    queryKey: ["admin-applications", id],
    queryFn: async () => (await http.get<ApplicantDetail>(`/admin/applications/${id}/`)).data,
  });
}

export function useDecide(id: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (status: ApplicationStatus) =>
      (await http.patch<ApplicantDetail>(`/admin/applications/${id}/`, { status })).data,
    onSuccess: (applicant) => {
      queryClient.setQueryData(["admin-applications", id], applicant);
      void queryClient.invalidateQueries({ queryKey: ["admin-applications", "list"] });
    },
  });
}
