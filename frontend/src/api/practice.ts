import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { http } from "./client";
import type { NewQuestion, Page, PracticeArea, PracticeQuestion, PracticeTest, PracticeTestListItem } from "./types";
import { clearDrafts } from "../utils/drafts";

export function usePracticeTests(page = 1, pageSize = 10) {
  return useQuery({
    queryKey: ["practice-tests", "list", page, pageSize],
    queryFn: async () =>
      (await http.get<Page<PracticeTestListItem>>("/practice-tests/", { params: { page, page_size: pageSize } })).data,
    placeholderData: keepPreviousData,
  });
}

export function usePracticeTest(id: string) {
  return useQuery({
    queryKey: ["practice-tests", id],
    queryFn: async () => (await http.get<PracticeTest>(`/practice-tests/${id}/`)).data,
  });
}

/** The server answers with the unfinished test of this area if there is one. */
export function useStartPracticeTest() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (area: PracticeArea) => (await http.post<PracticeTest>("/practice-tests/", { area })).data,
    onSuccess: (test) => {
      queryClient.setQueryData(["practice-tests", test.id], test);
      void queryClient.invalidateQueries({ queryKey: ["practice-tests", "list"] });
    },
  });
}

export function useSubmitPracticeTest(id: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (answers: (number | null)[]) =>
      (await http.post<PracticeTest>(`/practice-tests/${id}/submit/`, { answers })).data,
    onSuccess: (test) => {
      clearDrafts(id);
      queryClient.setQueryData(["practice-tests", id], test);
      void queryClient.invalidateQueries({ queryKey: ["practice-tests", "list"] });
    },
    // It may have been submitted already, for example in another tab. Then this shows the result.
    onError: () => queryClient.invalidateQueries({ queryKey: ["practice-tests", id] }),
  });
}

// --- Administrators. The server refuses these requests from anybody else. ---

export function useQuestions(area: PracticeArea | "", page = 1, pageSize = 10) {
  return useQuery({
    queryKey: ["admin-questions", "list", area, page, pageSize],
    queryFn: async () =>
      (await http.get<Page<PracticeQuestion>>("/admin/questions/", { params: { area: area || undefined, page, page_size: pageSize } })).data,
    placeholderData: keepPreviousData,
  });
}

export function useQuestion(id: string) {
  return useQuery({
    queryKey: ["admin-questions", id],
    queryFn: async () => (await http.get<PracticeQuestion>(`/admin/questions/${id}/`)).data,
  });
}

export function useCreateQuestion() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (question: NewQuestion) => (await http.post<PracticeQuestion>("/admin/questions/", question)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin-questions", "list"] }),
  });
}

export function useUpdateQuestion(id: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (changes: Partial<NewQuestion> & { is_active?: boolean }) =>
      (await http.patch<PracticeQuestion>(`/admin/questions/${id}/`, changes)).data,
    onSuccess: (question) => {
      queryClient.setQueryData(["admin-questions", id], question);
      void queryClient.invalidateQueries({ queryKey: ["admin-questions", "list"] });
    },
  });
}
