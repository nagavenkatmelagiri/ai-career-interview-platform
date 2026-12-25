import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { http } from "./client";
import { ApiError } from "./errors";
import type { Interview, InterviewListItem, NewInterview, Page } from "./types";
import { clearDrafts } from "../utils/drafts";

const POLL_MS = 2_000;

/** True while the server is writing questions or checking an answer. */
export function isWorking(interview: Interview): boolean {
  return interview.status === "PREPARING" || interview.questions.some((question) => question.status === "CHECKING");
}

export function useInterviews(page = 1, pageSize = 10) {
  return useQuery({
    queryKey: ["interviews", "list", page, pageSize],
    queryFn: async () =>
      (await http.get<Page<InterviewListItem>>("/interviews/", { params: { page, page_size: pageSize } })).data,
    placeholderData: keepPreviousData,
  });
}

export function useInterview(id: string) {
  return useQuery({
    queryKey: ["interviews", id],
    queryFn: async () => (await http.get<Interview>(`/interviews/${id}/`)).data,
    refetchInterval: ({ state }) => {
      const refused = state.error instanceof ApiError && (state.error.status ?? 500) < 500;
      return state.data && isWorking(state.data) && !refused ? POLL_MS : false;
    },
  });
}

export function useStartInterview() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (interview: NewInterview) => (await http.post<Interview>("/interviews/", interview)).data,
    onSuccess: (interview) => {
      queryClient.setQueryData(["interviews", interview.id], interview);
      void queryClient.invalidateQueries({ queryKey: ["interviews", "list"] });
    },
  });
}

/** Everything a person can do with one interview. Each call answers with the updated interview. */
export type InterviewAction =
  | { type: "answer"; number: number; answer: string }
  | { type: "retryCheck"; number: number }
  | { type: "retryQuestions" }
  | { type: "finish" };

export function useInterviewAction(id: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (action: InterviewAction) => {
      // An older answer from polling must not replace the result of this action.
      await queryClient.cancelQueries({ queryKey: ["interviews", id] });
      const body = action.type === "answer" ? { answer: action.answer } : undefined;
      return (await http.post<Interview>(`/interviews/${id}/${actionPath(action)}/`, body)).data;
    },
    onSuccess: (interview) => {
      queryClient.setQueryData(["interviews", id], interview);
      void queryClient.invalidateQueries({ queryKey: ["interviews", "list"] });
    },
    // The server may have saved the answer although its reply was lost.
    onError: () => queryClient.invalidateQueries({ queryKey: ["interviews", id] }),
  });
}

export function useDeleteInterview() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      await http.delete(`/interviews/${id}/`);
    },
    onSuccess: (_, id) => {
      clearDrafts(id);
      void queryClient.invalidateQueries({ queryKey: ["interviews", id], refetchType: "none" });
      void queryClient.invalidateQueries({ queryKey: ["interviews", "list"] });
    },
  });
}

function actionPath(action: InterviewAction): string {
  switch (action.type) {
    case "answer":
      return `questions/${action.number}/answer`;
    case "retryCheck":
      return `questions/${action.number}/retry`;
    case "retryQuestions":
      return "retry";
    case "finish":
      return "finish";
  }
}
