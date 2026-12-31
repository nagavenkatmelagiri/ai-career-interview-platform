import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import type { Interview } from "../api/types";
import { mockApi, page, type Reply } from "../test/api";
import { interview, job, question, resume } from "../test/data";
import { renderApp } from "../test/render";

const lists = {
  "GET /auth/me": () => ({ data: { first_name: "Asha" } }),
  "GET /resumes/": () => page([resume]),
  "GET /jobs/": () => page([job]),
  "GET /matches/": () => page([]),
  "GET /interviews/": () => page([]),
};
const checked = question({
  status: "CHECKED", answer: "It never changes after creation",
  points: [
    { point: "Tuples cannot be changed.", covered: true, quote: "never changes after creation" },
    { point: "Tuples can be dictionary keys.", covered: false, quote: null },
  ],
});
const story = question({
  number: 2, kind: "behavioural", topic: "Teamwork", question: "Tell me about a team.", status: "CHECKED",
  answer: "Our club lost its kites", tips: ["Finish with what happened."],
  star: [
    { part: "situation", quote: "Our club lost its kites" }, { part: "task", quote: null },
    { part: "action", quote: null }, { part: "result", quote: null },
  ],
});
const report = {
  is_final: true, technical_score: 50, calculation: "1/2 = 1 of 2 expected points. 1 ÷ 2 × 100 = 50.00", notes: [],
  strong_areas: [], weak_areas: ["Python"], missed_points: [{ topic: "Python", points: ["Tuples can be dictionary keys."] }],
  skill_gaps: [{ skill: "Docker", is_required: true }],
};
const finished = interview({
  status: "COMPLETED", answered_count: 2, technical_score: 50, completed_at: "2026-01-04T11:00:00Z",
  questions: [checked, story], report,
});

/** Serves whatever `current` holds, so a test can change the interview over time. */
function serve(first: Interview, more: Parameters<typeof mockApi>[0] = {}) {
  const server: { current: Interview; calls: string[] } = { current: first, calls: [] };
  server.calls = mockApi({ ...lists, "GET /interviews/i1/": () => ({ data: server.current }), ...more });
  return server;
}

test("an interview is started with the chosen options", async () => {
  const user = userEvent.setup();
  const sent: unknown[] = [];
  let reply: Reply = { status: 409, data: { detail: "No technical skills were found.", code: "no_technical_topics" } };
  serve(interview({ status: "PREPARING", questions: [] }), {
    "POST /interviews/": (request) => {
      sent.push(JSON.parse(request.data));
      return reply;
    },
  });
  renderApp("/interviews/new");
  expect(await screen.findByRole("radio", { name: /Mixed/ })).toBeChecked();
  await user.click(screen.getByRole("radio", { name: /Behavioural/ }));
  await user.selectOptions(screen.getByLabelText("Number of questions"), "3");
  await user.click(screen.getByRole("button", { name: "Start interview" }));
  expect(await screen.findByText("No technical skills were found.")).toBeVisible();
  expect(sent).toEqual([{ resume_id: "r1", job_id: "j1", interview_type: "BEHAVIORAL", question_count: 3 }]);

  reply = { status: 201, data: interview({ status: "PREPARING", questions: [] }) };
  await user.click(screen.getByRole("button", { name: "Start interview" }));
  expect(await screen.findByText(/Writing your questions/)).toBeVisible();
});

test("the questions appear when ready, and then polling stops", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  try {
    const server = serve(interview({ status: "PREPARING", questions: [] }));
    renderApp("/interviews/i1");
    await screen.findByText(/Writing your questions/);
    server.current = interview();
    await vi.advanceTimersByTimeAsync(2_500);
    expect(await screen.findByRole("heading", { name: "What is a tuple?" })).toBeVisible();
    const before = server.calls.length;
    await vi.advanceTimersByTimeAsync(10_000);
    expect(server.calls).toHaveLength(before);
  } finally {
    vi.useRealTimers();
  }
});

test("a failed start can be tried again", async () => {
  const error = { code: "model_unavailable", message: "The local AI model did not answer." };
  serve(interview({ status: "FAILED", error, questions: [] }), {
    "POST /interviews/i1/retry/": () => ({ data: interview() }),
  });
  renderApp("/interviews/i1");
  const alert = await screen.findByRole("alert");
  expect(alert).toHaveTextContent("The AI model did not answer.");
  expect(alert).not.toHaveTextContent(/local/); // Where the model runs depends on the hosting.
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findByText("Question 1 of 2")).toBeVisible();
});

test("an answer is checked, explained and followed by the next question", async () => {
  const user = userEvent.setup();
  const next = question({ number: 2, question: "What is a list?" });
  const sent: unknown[] = [];
  serve(interview(), {
    "POST /interviews/i1/questions/1/answer/": (request) => {
      sent.push(JSON.parse(request.data));
      return { data: interview({ answered_count: 1, questions: [checked, next] }) };
    },
  });
  renderApp("/interviews/i1");
  await user.click(await screen.findByRole("button", { name: "Send answer" }));
  expect(screen.getByText("Write an answer first.")).toBeVisible();
  expect(sent).toEqual([]);

  await user.type(screen.getByLabelText("Your answer"), "It never changes after creation");
  expect(sessionStorage.getItem("answer-draft:i1:1")).toBe("It never changes after creation");
  await user.click(screen.getByRole("button", { name: "Send answer" }));
  expect(await screen.findByText("You covered 1 of 2 expected points")).toBeVisible();
  expect(screen.getByText("never changes after creation").closest("p")).toHaveTextContent("You wrote: “never changes after creation”");
  expect(sent).toEqual([{ answer: "It never changes after creation" }]);
  expect(sessionStorage.getItem("answer-draft:i1:1")).toBeNull();

  await user.click(screen.getByRole("button", { name: "Next question" }));
  expect(screen.getByRole("heading", { name: "What is a list?" })).toHaveFocus();
  expect(screen.getByLabelText("Your answer")).toHaveValue("");
});

test("the question list keeps the topic of the next question hidden", async () => {
  serve(interview({
    question_count: 3, answered_count: 1,
    questions: [checked, question({ number: 2, topic: "Redis", question: "What is a cache?" }), question({ number: 3, topic: "Secret topic" })],
  }));
  renderApp("/interviews/i1");
  const list = await screen.findByRole("complementary", { name: "Questions" });
  expect(within(list).getAllByRole("listitem").map((item) => item.textContent)).toEqual([
    "PythonTechnical, 1 of 2 points", "RedisTechnical", "Question 3Not asked yet",
  ]);
  expect(screen.queryByText(/Secret topic/)).not.toBeInTheDocument();
});

test("an unsent answer survives a reload and a failed request, but not logging out", async () => {
  const user = userEvent.setup();
  serve(interview(), { "POST /interviews/i1/questions/1/answer/": () => ({ status: 503 }) });
  const first = renderApp("/interviews/i1");
  await user.type(await screen.findByLabelText("Your answer"), "A fixed list");
  await user.click(screen.getByRole("button", { name: "Send answer" }));
  expect(await screen.findByRole("alert")).toBeVisible();
  first.unmount();

  renderApp("/interviews/i1");
  expect(await screen.findByLabelText("Your answer")).toHaveValue("A fixed list");
  await user.click(screen.getByRole("link", { name: "Back to all interviews" }));
  await user.click(await screen.findByRole("button", { name: /Account and settings/ }));
  await user.click(screen.getByRole("button", { name: "Log out" }));
  await screen.findByRole("heading", { name: "Log in" });
  expect(Object.keys(sessionStorage)).toEqual([]);
});

test("an unsent answer survives an expired session", async () => {
  const expired: Reply = { status: 401, data: { detail: "Expired.", code: "token_not_valid" } };
  serve(interview(), {
    "POST /interviews/i1/questions/1/answer/": () => expired, "POST /auth/token/refresh": () => expired,
  });
  renderApp("/interviews/i1");
  await userEvent.type(await screen.findByLabelText("Your answer"), "A fixed list");
  await userEvent.click(screen.getByRole("button", { name: "Send answer" }));
  expect(await screen.findByText(/Your session has ended/)).toBeVisible();
  expect(sessionStorage.getItem("answer-draft:i1:1")).toBe("A fixed list");
});

test("finishing early asks first and says what it means for the score", async () => {
  const user = userEvent.setup();
  const server = serve(interview(), {
    "POST /interviews/i1/finish/": () => {
      server.current = finished;
      return { data: finished };
    },
  });
  renderApp("/interviews/i1");
  await user.click(await screen.findByRole("button", { name: "Finish early" }));
  expect(screen.getByRole("dialog")).toHaveTextContent("Questions without an answer: 2. Technical ones count as missed");
  await user.click(screen.getByRole("button", { name: "Finish interview" }));
  expect(await screen.findByRole("heading", { name: "Interview report" })).toBeVisible();
});

test("the report shows the arithmetic, what to study and unscored stories", async () => {
  serve(finished);
  renderApp("/interviews/i1/report");
  const score = (await screen.findByRole("heading", { name: "Technical score" })).closest("section")!;
  expect(score).toHaveTextContent("50 / 100");
  expect(score).toHaveTextContent("1 ÷ 2 × 100 = 50.00");
  expect(score).toHaveTextContent("it can be wrong");
  const study = screen.getByRole("heading", { name: "What to study" }).closest("section")!;
  expect(study).toHaveTextContent("Tuples can be dictionary keys.");
  expect(study).toHaveTextContent("Docker: required");
  const behavioural = screen.getByRole("heading", { name: "Question 2: Teamwork" }).closest("section")!;
  expect(within(behavioural).getByText("Not scored")).toBeVisible();
  expect(within(behavioural).getAllByText("Not found")).toHaveLength(3);
  expect(behavioural).not.toHaveTextContent(/\d+ (of|\/) \d+/);
});

test("a report without a score never shows zero, and failed checks can be repeated", async () => {
  const failed = question({
    status: "FAILED", answer: "A fixed list", error: { code: "model_unavailable", message: "The model did not answer." },
  });
  const unfinished = interview({
    status: "COMPLETED", answered_count: 1, questions: [failed, question({ number: 2, status: "NOT_ANSWERED" })],
    report: { ...report, is_final: false, technical_score: null, calculation: null, notes: ["Answers that could not be checked: 1."], missed_points: [] },
  });
  serve(unfinished, { "POST /interviews/i1/questions/1/retry/": () => ({ data: finished }) });
  renderApp("/interviews/i1/report");
  const score = (await screen.findByRole("heading", { name: "Technical score" })).closest("section")!;
  expect(score).toHaveTextContent("Not scored");
  expect(score).not.toHaveTextContent("/ 100");
  expect(screen.getByText("You did not answer this question.")).toBeVisible();
  expect(screen.getByText(/The AI model did not answer\..*Your answer is saved\./)).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: "Check again" }));
  await waitFor(() => expect(score).toHaveTextContent("50 / 100"));
});

test("history and dashboard show scores, progress and unscored interviews", async () => {
  const rows = [
    interview({ id: "a", job_title: "Scored", status: "COMPLETED", technical_score: 0 }),
    interview({ id: "b", job_title: "Stories", status: "COMPLETED", interview_type: "BEHAVIORAL" }),
    interview({ id: "c", job_title: "Open" }),
  ];
  mockApi({ ...lists, "GET /interviews/": () => page(rows) });
  const { unmount } = renderApp("/interviews");
  const row = (name: RegExp) => screen.getByRole("link", { name }).closest("li");
  await screen.findByRole("link", { name: /Scored/ });
  expect(row(/Scored/)).toHaveTextContent("0 / 100");
  expect(row(/Stories/)).toHaveTextContent("Not scored");
  expect(row(/Open/)).toHaveTextContent("0 of 2 answered");
  unmount();
  renderApp("/");
  await screen.findByRole("link", { name: "Stories" });
  expect(row(/Scored/)).toHaveTextContent("0 / 100");
  expect(row(/Stories/)).toHaveTextContent("Not scored");
});

test("one interview can be deleted, with its unsent answers", async () => {
  const user = userEvent.setup();
  const { calls } = serve(interview(), { "DELETE /interviews/i1/": () => ({ status: 204 }) });
  sessionStorage.setItem("answer-draft:i1:1", "half an answer");
  sessionStorage.setItem("answer-draft:i2:1", "another interview");
  renderApp("/interviews/i1");
  await user.click(await screen.findByRole("button", { name: "Delete" }));
  expect(screen.getByRole("dialog", { name: "Delete this interview?" })).toHaveTextContent("erased permanently");
  expect(calls).not.toContain("DELETE /interviews/i1/");
  await user.click(screen.getByRole("button", { name: "Delete interview" }));
  expect(await screen.findByRole("heading", { name: "Interviews" })).toBeVisible();
  expect(sessionStorage.getItem("answer-draft:i1:1")).toBeNull();
  expect(sessionStorage.getItem("answer-draft:i2:1")).toBe("another interview");
});
