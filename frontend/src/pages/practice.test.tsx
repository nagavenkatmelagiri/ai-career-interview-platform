import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import type { PracticeQuestion, PracticeTest } from "../api/types";
import { mockApi, page, type Reply } from "../test/api";
import { renderApp } from "../test/render";

const COUNT = 3;
const open: PracticeTest = {
  id: "t1", area: "DATABASE", question_count: COUNT, score: null, created_at: "2026-01-02T10:00:00Z", submitted_at: null,
  questions: [1, 2, 3].map((number) => ({
    number, topic: "Keys", text: `Question text ${number}`, options: ["Red", "Green", "Blue", "Pink"].map((name) => `${name} ${number}`),
    chosen: null, correct: null, explanation: null,
  })),
};
function done(chosen: (number | null)[]): PracticeTest {
  return {
    ...open, submitted_at: "2026-01-02T10:10:00Z", score: chosen.filter((option) => option === 1).length,
    questions: open.questions.map((question, index) => ({ ...question, chosen: chosen[index], correct: 1, explanation: `Because ${question.number}.` })),
  };
}
const submitted: { answers: (number | null)[] }[] = [];
function mockTest() {
  submitted.length = 0;
  return mockApi({
    "GET /practice-tests/t1/": () => ({ data: open }),
    "POST /practice-tests/t1/submit/": (request) => {
      submitted.push(JSON.parse(request.data));
      return { data: done(submitted[0].answers) };
    },
    "GET /practice-tests/": () => page([]),
  });
}
const go = (name: string | RegExp) => userEvent.click(screen.getByRole("button", { name }));
const pick = (name: string) => userEvent.click(screen.getByRole("radio", { name }));

test("a person moves between questions in any order and changes an answer", async () => {
  mockTest();
  renderApp("/practice/t1");
  expect(await screen.findByText("Question text 1")).toBeVisible();
  expect(screen.getByRole("button", { name: "Previous" })).toBeDisabled();
  await pick("Red 1");
  expect(screen.getByText("1 of 3 answered")).toBeVisible();

  await go("Next");
  expect(screen.getByRole("group", { name: "Question text 2" })).toBeVisible();
  expect(screen.getByText("Question text 2")).toHaveFocus();
  await go("Question 3, empty");
  expect(screen.getByRole("button", { name: "Question 3, empty" })).toHaveAttribute("aria-current", "step");
  expect(screen.queryByRole("button", { name: "Next" })).toBeNull();
  await pick("Green 3");
  await go("Previous");
  await pick("Green 2");
  await go("Question 1, answered");
  expect(screen.getByRole("radio", { name: "Red 1" })).toBeChecked();
  await pick("Green 1");

  await go("Submit test"); // Every question is answered, so it can be sent from here.
  expect(await screen.findByRole("heading", { name: "You got 3 of 3 right" })).toBeVisible();
  expect(submitted).toEqual([{ answers: [1, 1, 1] }]);
});

test("empty questions are counted before submitting", async () => {
  mockTest();
  renderApp("/practice/t1");
  await screen.findByText("Question text 1");
  expect(screen.queryByRole("button", { name: "Submit test" })).toBeNull();
  await pick("Pink 1");
  await go("Question 3, empty");
  await go("Submit test");
  expect(screen.getByText(/2 questions without an answer/)).toBeVisible();
  expect(submitted).toEqual([]);
  await go("Cancel");
  await go("Question 2, empty");
  await pick("Green 2");
  await go("Question 3, empty");
  await go("Submit test");
  expect(screen.getByText(/1 question without an answer/)).toBeVisible();
  await go("Submit anyway");
  expect(await screen.findByRole("heading", { name: "You got 1 of 3 right" })).toBeVisible();
  expect(submitted).toEqual([{ answers: [3, 1, null] }]);

  const [first, second, third] = screen.getAllByRole("heading", { level: 2 }).map((title) => title.closest("li")!);
  expect(within(first).getByText("Wrong")).toBeVisible();
  expect(within(first).getByText("Pink 1").closest("li")).toHaveTextContent("Your answer");
  expect(within(first).getByText("Green 1").closest("li")).toHaveTextContent("Correct answer");
  expect(within(second).getByText("Green 2").closest("li")).toHaveTextContent("Your answer, correct");
  expect(within(third).getByText("Not answered")).toBeVisible();
  expect(within(third).getByText("Because 3.")).toBeVisible();
});

test("answers survive a reload, and are forgotten once submitted", async () => {
  mockTest();
  const view = renderApp("/practice/t1");
  await screen.findByText("Question text 1");
  await pick("Red 1"); // Position 0 must not be mistaken for an empty answer.
  view.unmount();
  renderApp("/practice/t1");
  expect(await screen.findByText("Question text 2")).toBeVisible(); // The first empty question.
  await pick("Red 2");
  await go("Next");
  await pick("Red 3");
  await go("Submit test");
  await screen.findByRole("heading", { name: "You got 0 of 3 right" });
  expect(submitted).toEqual([{ answers: [0, 0, 0] }]);
  expect(Object.keys(sessionStorage).filter((key) => key.includes("t1"))).toEqual([]);
});

test("a test that was submitted in another tab shows its result", async () => {
  let current: PracticeTest = open;
  mockApi({
    "GET /practice-tests/t1/": () => ({ data: current }),
    "POST /practice-tests/t1/submit/": () => {
      current = done([1, 1, null]);
      return { status: 409, data: { detail: "This test was already submitted.", code: "already_submitted" } };
    },
  });
  renderApp("/practice/t1");
  await screen.findByText("Question text 1");
  await go("Question 3, empty");
  await go("Submit test");
  await go("Submit anyway");
  expect(await screen.findByRole("heading", { name: "You got 2 of 3 right" })).toBeVisible();
});

test("the list shows scores and offers to continue an unfinished test", async () => {
  const sent: unknown[] = [];
  let reply: Reply = { status: 409, data: { detail: "There are not enough questions in this area yet.", code: "not_enough_questions" } };
  mockApi({
    "GET /practice-tests/": () => page([open, { ...done([1, 1, 0]), id: "t2", area: "APTITUDE" }]),
    "GET /practice-tests/t1/": () => ({ data: open }),
    "POST /practice-tests/": (request) => {
      sent.push(JSON.parse(request.data));
      return reply;
    },
  });
  renderApp("/practice");
  expect((await screen.findByRole("link", { name: "Database test" })).closest("li")).toHaveTextContent("Not finished");
  expect(screen.getByRole("link", { name: "Aptitude test" }).closest("li")).toHaveTextContent("2 of 3");
  await go("Start aptitude test");
  expect(await screen.findByText("There are not enough questions in this area yet.")).toBeVisible();
  reply = { data: open };
  await go("Continue database test");
  expect(await screen.findByText("Question text 1")).toBeVisible();
  expect(sent).toEqual([{ area: "APTITUDE" }, { area: "DATABASE" }]);
});

// --- Administrators ---

const person = {
  id: "u1", email: "admin@example.com", first_name: "Asha", last_name: "", target_title: null,
  experience_level: "JUNIOR", date_joined: "2026-01-01T00:00:00Z", email_confirmed: true, is_admin: true,
};
const question: PracticeQuestion = {
  id: "q1", area: "DATABASE", topic: "Keys", text: "Which key?", options: ["One", "Two", "Three", "Four"], correct: 2,
  explanation: "Three.", is_active: true, created_at: "2026-01-01T00:00:00Z",
};

test("for everybody else the question pages do not exist", async () => {
  const calls = mockApi({ "GET /auth/me": () => ({ data: { ...person, is_admin: false } }) });
  for (const path of ["/admin/questions", "/admin/questions/q1"]) {
    const { unmount } = renderApp(path);
    expect(await screen.findByRole("heading", { name: "Page not found" })).toBeVisible();
    expect(screen.queryByRole("link", { name: "Manage questions" })).toBeNull();
    unmount();
  }
  expect(calls.filter((call) => call.includes("/admin/"))).toEqual([]);
});

test("an administrator adds a question after the mistakes are corrected", async () => {
  const user = userEvent.setup();
  const sent: unknown[] = [];
  const areas: unknown[] = [];
  mockApi({
    "GET /auth/me": () => ({ data: person }),
    "GET /admin/questions/": (request) => {
      areas.push(request.params.area);
      return page([question, { ...question, id: "q2", text: "Old one", is_active: false }]);
    },
    "POST /admin/questions/": (request) => {
      sent.push(JSON.parse(request.data));
      return { status: 201, data: question };
    },
  });
  renderApp("/admin/questions");
  expect((await screen.findByRole("link", { name: "Old one" })).closest("li")).toHaveTextContent("Off");
  await user.click(screen.getByRole("button", { name: "Add question" }));
  expect(screen.getAllByText("Write this option.")).toHaveLength(4);
  expect(screen.getByText("Enter a topic.")).toBeVisible();

  await user.selectOptions(screen.getByLabelText("Area"), "Database");
  await user.type(screen.getByLabelText("Topic"), "Keys");
  await user.type(screen.getByLabelText("Question"), "Which key?");
  for (const [index, name] of ["One", "Two", "Three", "One"].entries()) await user.type(screen.getByLabelText(`Option ${index + 1}`), name);
  await user.type(screen.getByLabelText("Explanation"), "Three.");
  await user.selectOptions(screen.getByLabelText("Right answer"), "Option 3: Three");
  await user.click(screen.getByRole("button", { name: "Add question" }));
  expect(screen.getByText("Every option must be different.")).toBeVisible();
  expect(sent).toEqual([]);

  await user.clear(screen.getByLabelText("Option 4"));
  await user.type(screen.getByLabelText("Option 4"), "Four");
  await user.click(screen.getByRole("button", { name: "Add question" }));
  await waitFor(() => expect(screen.getByLabelText("Question")).toHaveValue("")); // Ready for the next one.
  const { area, topic, text, options, correct, explanation } = question;
  expect(sent).toEqual([{ area, topic, text, options, correct, explanation }]);

  await user.selectOptions(screen.getByLabelText("Show"), "Aptitude");
  await waitFor(() => expect(areas.at(-1)).toBe("APTITUDE"));
});

test("a question is changed and switched off", async () => {
  const user = userEvent.setup();
  const sent: object[] = [];
  let current = question;
  mockApi({
    "GET /auth/me": () => ({ data: person }),
    "GET /admin/questions/q1/": () => ({ data: current }),
    "PATCH /admin/questions/q1/": (request) => {
      sent.push(JSON.parse(request.data));
      current = { ...current, ...JSON.parse(request.data) };
      return { data: current };
    },
  });
  renderApp("/admin/questions/q1");
  expect(await screen.findByLabelText("Right answer")).toHaveValue("2");
  await user.selectOptions(screen.getByLabelText("Right answer"), "Option 1: One");
  await user.click(screen.getByRole("button", { name: "Save changes" }));
  expect(await screen.findByText("Question saved")).toBeVisible();
  await user.click(screen.getByRole("button", { name: "Switch off" }));
  expect(await screen.findByRole("button", { name: "Switch on" })).toBeVisible();
  expect(sent).toEqual([expect.objectContaining({ correct: 0, text: "Which key?" }), { is_active: false }]);
});
