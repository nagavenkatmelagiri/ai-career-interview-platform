import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import type { JobDetail, JobQuestion } from "../api/types";
import { mockApi, page, type Reply } from "../test/api";
import { job, jobDetail } from "../test/data";
import { renderApp } from "../test/render";

const person = {
  id: "u1", email: "admin@example.com", first_name: "Asha", last_name: "", target_title: null,
  experience_level: "JUNIOR", date_joined: "2026-01-01T00:00:00Z", email_confirmed: true, is_admin: true,
};
const asAdmin = { "GET /auth/me": () => ({ data: person }), "GET /admin/jobs/": () => page([job]), "GET /admin/jobs/j1/interview-questions/": () => page([]) };
const TEXT = `We build kites.\n- React\n- ${"Docker ".repeat(10)}`;

test("for everybody else the admin pages do not exist, and nothing is asked", async () => {
  const calls = mockApi({ "GET /auth/me": () => ({ data: { ...person, is_admin: false } }) });
  for (const path of ["/admin/jobs", "/admin/jobs/j1"]) {
    const { unmount } = renderApp(path);
    expect(await screen.findByRole("heading", { name: "Page not found" })).toBeVisible();
    unmount();
  }
  expect(calls.filter((call) => call.includes("/admin/"))).toEqual([]);
});

test("an administrator sees the menu item and every job", async () => {
  const closed = { ...job, id: "j2", title: "Kite Tester", is_open: false };
  mockApi({ ...asAdmin, "GET /admin/jobs/": () => page([job, closed]) });
  renderApp("/admin/jobs");
  expect((await screen.findAllByRole("link", { name: "Manage jobs" }))[0]).toHaveAttribute("href", "/admin/jobs");
  const rows = within((await screen.findByRole("heading", { name: "All jobs" })).closest("section")!);
  expect((await rows.findByText("Kite Developer")).closest("li")).toHaveTextContent("Ready");
  expect(rows.getByText("Kite Tester").closest("li")).toHaveTextContent("Closed");
});

test("a new job is checked, sent with its line breaks and opened", async () => {
  const user = userEvent.setup();
  const sent: { text: string }[] = [];
  mockApi({
    ...asAdmin, "GET /admin/jobs/j1/": () => ({ data: jobDetail }),
    "POST /admin/jobs/": (request) => {
      sent.push(JSON.parse(request.data));
      return { status: 201, data: job };
    },
  });
  renderApp("/admin/jobs");
  await user.click(await screen.findByRole("button", { name: "Add job" }));
  expect(screen.getByText("Enter a job title.")).toBeVisible();
  expect(screen.getByText(/too short to analyze/)).toBeVisible();
  expect(sent).toEqual([]);

  await user.type(screen.getByLabelText("Job title"), "Kite Developer");
  fireEvent.change(screen.getByLabelText("Job description"), { target: { value: TEXT } });
  await user.click(screen.getByRole("button", { name: "Add job" }));
  expect(await screen.findByRole("heading", { name: "Kite Developer", level: 1 })).toBeVisible();
  expect(sent[0].text).toBe(TEXT);
});

test("a job is changed, closed and opened again", async () => {
  const user = userEvent.setup();
  const sent: object[] = [];
  let current: JobDetail = { ...jobDetail, text: TEXT };
  mockApi({
    ...asAdmin, "GET /admin/jobs/j1/": () => ({ data: current }),
    "PATCH /admin/jobs/j1/": (request) => {
      const changes = JSON.parse(request.data);
      sent.push(changes);
      current = { ...current, ...changes };
      return { data: current };
    },
  });
  renderApp("/admin/jobs/j1");
  const title = await screen.findByLabelText("Job title");
  expect(title).toHaveValue("Kite Developer");
  await user.type(title, " II");
  await user.click(screen.getByRole("button", { name: "Save changes" }));
  expect(await screen.findByRole("heading", { name: "Kite Developer II", level: 1 })).toBeVisible();
  expect(sent[0]).toEqual({ title: "Kite Developer II", company: "Kite Co", location: "", text: TEXT });

  await user.click(screen.getByRole("button", { name: "Close job" }));
  await user.click(await screen.findByRole("button", { name: "Open job" }));
  expect(await screen.findByRole("button", { name: "Close job" })).toBeVisible();
  expect(sent.slice(1)).toEqual([{ is_open: false }, { is_open: true }]);
});

test("a failed job can be read again", async () => {
  const user = userEvent.setup();
  const failed = { ...jobDetail, status: "FAILED", ready_to_match: false, error: { code: "x", message: "It went wrong." } };
  let current: object = failed;
  mockApi({
    ...asAdmin, "GET /admin/jobs/j1/": () => ({ data: current }),
    "PATCH /admin/jobs/j1/": (request) => {
      expect(JSON.parse(request.data)).toEqual({});
      current = jobDetail;
      return { data: current };
    },
  });
  renderApp("/admin/jobs/j1");
  expect(await screen.findByText("It went wrong.")).toBeVisible();
  await user.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findByRole("heading", { name: "What this job asks for" })).toBeVisible();
});

test("a used job is not deleted, and an unused one is", async () => {
  const user = userEvent.setup();
  let reply: Reply = { status: 409, data: { detail: "People have already used this job.", code: "job_in_use" } };
  mockApi({ ...asAdmin, "GET /admin/jobs/j1/": () => ({ data: jobDetail }), "DELETE /admin/jobs/j1/": () => reply });
  renderApp("/admin/jobs/j1");
  await user.click(await screen.findByRole("button", { name: "Delete" }));
  await user.click(screen.getByRole("button", { name: "Delete job" }));
  expect(await screen.findByText("People have already used this job.")).toBeVisible();
  reply = { status: 204 };
  await user.click(screen.getByRole("button", { name: "Delete job" }));
  await waitFor(() => expect(screen.getByRole("heading", { name: "Manage jobs" })).toBeVisible());
});

test("interview questions are checked, added, changed and deleted", async () => {
  const user = userEvent.setup();
  const sent: object[] = [];
  let questions: JobQuestion[] = [];
  mockApi({
    ...asAdmin, "GET /admin/jobs/j1/": () => ({ data: jobDetail }),
    "GET /admin/jobs/j1/interview-questions/": () => page(questions),
    "POST /admin/jobs/j1/interview-questions/": (request) => {
      const values = JSON.parse(request.data);
      sent.push(values);
      questions = [{ ...values, id: "q1", created_at: "2026-01-03T10:00:00Z" }];
      return { status: 201, data: questions[0] };
    },
    "PATCH /admin/interview-questions/q1/": (request) => {
      const values = JSON.parse(request.data);
      sent.push(values);
      questions = [{ ...questions[0], ...values }];
      return { data: questions[0] };
    },
    "DELETE /admin/interview-questions/q1/": () => {
      questions = [];
      return { status: 204 };
    },
  });
  renderApp("/admin/jobs/j1");
  await user.click(await screen.findByRole("button", { name: "Add a question" }));
  await user.click(screen.getByRole("button", { name: "Add question" }));
  for (const text of ["Enter a topic.", "Write the question.", "Write 2 to 5 points, each on its own line."]) {
    expect(screen.getByText(text)).toBeVisible();
  }
  expect(sent).toEqual([]);

  await user.type(screen.getByLabelText("Topic"), "Wind");
  await user.type(screen.getByLabelText("Question"), "Why a tail?");
  fireEvent.change(screen.getByLabelText("What a good answer says"), { target: { value: "It adds drag.\n\n  It steadies the kite. \n" } });
  await user.click(screen.getByRole("button", { name: "Add question" }));
  expect(await screen.findByRole("heading", { name: "Why a tail?" })).toBeVisible();

  await user.click(screen.getByRole("button", { name: "Edit: Why a tail?" }));
  expect(screen.getByLabelText("What a good answer says")).toHaveValue("It adds drag.\nIt steadies the kite.");
  await user.selectOptions(screen.getByLabelText("Type of question"), "Behavioural");
  expect(screen.queryByLabelText("What a good answer says")).not.toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Save question" }));
  expect(await screen.findByText("Behavioural")).toBeVisible();
  expect(sent).toEqual([
    { kind: "TECHNICAL", topic: "Wind", text: "Why a tail?", points: ["It adds drag.", "It steadies the kite."] },
    { kind: "BEHAVIORAL", topic: "Wind", text: "Why a tail?", points: [] },
  ]);

  await user.click(screen.getByRole("button", { name: "Delete: Why a tail?" }));
  await user.click(screen.getByRole("button", { name: "Delete question" }));
  await waitFor(() => expect(screen.queryByRole("heading", { name: "Why a tail?" })).not.toBeInTheDocument());
});
