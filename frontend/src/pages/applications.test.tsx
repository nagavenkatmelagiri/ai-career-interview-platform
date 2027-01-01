import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import type { Applicant, Application } from "../api/types";
import { mockApi, page, type Reply } from "../test/api";
import { job, jobDetail, resume, resumeDetail } from "../test/data";
import { renderApp } from "../test/render";

const person = {
  id: "u1", email: "asha@example.com", first_name: "Asha", last_name: "", target_title: null,
  experience_level: "JUNIOR", date_joined: "2026-01-01T00:00:00Z", email_confirmed: true, is_admin: false,
};
const application: Application = {
  id: "a1", status: "APPLIED", resume_id: "r1", resume_name: "asha.pdf", job_id: "j1", job_title: "Kite Developer",
  company: "Kite Co", created_at: "2026-01-03T10:00:00Z",
};
const routes = {
  "GET /auth/me": () => ({ data: person }),
  "GET /resumes/": () => page([{ ...resume, id: "r2", file_name: "newer.pdf" }, resume]),
  "GET /jobs/": () => page([job]),
  "GET /jobs/j1/": () => ({ data: jobDetail }),
  "GET /jobs/j1/status/": () => ({ data: job }),
};

test("the apply page says what will be seen, then sends the chosen resume", async () => {
  const user = userEvent.setup();
  let sent: object | null = null;
  let reply: Reply = { status: 409, data: { detail: "This job is closed.", code: "job_closed" } };
  let mine: Application[] = [];
  mockApi({
    ...routes, "GET /applications/": () => page(mine),
    "POST /applications/": (request) => {
      sent = JSON.parse(request.data);
      return reply;
    },
  });
  renderApp("/jobs/j1");
  await user.click(await screen.findByRole("link", { name: "Apply for Kite Developer" }));

  expect(await screen.findByRole("heading", { name: "Apply: Kite Developer" })).toBeVisible();
  const notice = (await screen.findByText(/administrators of this website can see/)).parentElement!;
  for (const text of [/name and email/, /resume you choose/, /matches this job/, /practice interview/, /withdraw at any time/]) {
    expect(notice).toHaveTextContent(text);
  }
  expect(sent).toBeNull();
  await user.selectOptions(screen.getByLabelText("Resume"), "asha.pdf");
  await user.click(screen.getByRole("button", { name: "Send application" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("This job is closed.");
  expect(sent).toEqual({ job_id: "j1", resume_id: "r1" });

  reply = { status: 201, data: application };
  mine = [application];
  await user.click(screen.getByRole("button", { name: "Send application" }));
  expect(await screen.findByRole("heading", { name: "Applications" })).toBeVisible();
  expect(await screen.findByText("Applied")).toBeVisible();
});

test("a job that was applied for shows the status instead of the button", async () => {
  mockApi({ ...routes, "GET /applications/": () => page([{ ...application, status: "SHORTLISTED" }]) });
  const { unmount } = renderApp("/jobs/j1");
  expect(await screen.findByText("Shortlisted")).toBeVisible();
  expect(screen.queryByRole("link", { name: /^Apply/ })).not.toBeInTheDocument();
  unmount();
  renderApp("/jobs/j1/apply");
  expect(await screen.findByText(/already applied/)).toBeVisible();
  expect(screen.queryByRole("button", { name: "Send application" })).not.toBeInTheDocument();
});

test("the resume from the address is chosen, and a closed job takes no applications", async () => {
  let current = jobDetail;
  mockApi({ ...routes, "GET /applications/": () => page([]), "GET /jobs/j1/": () => ({ data: current }) });
  const { unmount } = renderApp("/jobs/j1/apply?resume=r1");
  expect(await screen.findByLabelText("Resume")).toHaveValue("r1");
  unmount();
  current = { ...jobDetail, is_open: false };
  renderApp("/jobs/j1/apply");
  expect(await screen.findByText("This job does not take applications.")).toBeVisible();
});

test("an application is withdrawn only after a second question", async () => {
  const user = userEvent.setup();
  let mine = [{ ...application, status: "REJECTED" }];
  const calls = mockApi({
    ...routes, "GET /applications/": () => page(mine),
    "DELETE /applications/a1/": () => {
      mine = [];
      return { status: 204 };
    },
  });
  renderApp("/applications");
  expect(await screen.findByText("Not selected")).toBeVisible();
  await user.click(screen.getByRole("button", { name: "Withdraw from Kite Developer" }));
  const dialog = within(screen.getByRole("dialog"));
  expect(calls.some((call) => call.startsWith("DELETE"))).toBe(false);
  await user.click(dialog.getByRole("button", { name: "Withdraw" }));
  expect(await screen.findByText("No applications yet")).toBeVisible();
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
});

// --- Administrators ---------------------------------------------------------

const applicant: Applicant = {
  ...application, name: "Ben Roy", email: "ben@example.com", match_score: 72.67, interview_score: 60,
  interview_completed_at: "2026-01-04T10:00:00Z",
};
const asAdmin = {
  "GET /auth/me": () => ({ data: { ...person, is_admin: true } }), "GET /admin/jobs/": () => page([job]),
};

test("for everybody else the applicant pages do not exist", async () => {
  const calls = mockApi(routes);
  for (const path of ["/admin/applications", "/admin/applications/a1"]) {
    const { unmount } = renderApp(path);
    expect(await screen.findByRole("heading", { name: "Page not found" })).toBeVisible();
    unmount();
  }
  expect(calls.filter((call) => call.includes("/admin/"))).toEqual([]);
});

test("applicants are listed with their results and can be filtered", async () => {
  const user = userEvent.setup();
  const asked: object[] = [];
  mockApi({
    ...asAdmin,
    "GET /admin/applications/": ({ params }) => {
      asked.push({ job: params.job, status: params.status });
      return page(params.status ? [] : [
        applicant,
        { ...applicant, id: "a2", name: "", email: "no-name@example.com", match_score: null, interview_score: null },
        { ...applicant, id: "a3", name: "Cy", interview_score: null, interview_completed_at: null }]);
    },
  });
  renderApp("/admin/applications?job=j1");
  const row = async (name: string) => (await screen.findByRole("link", { name })).closest("li")!;
  expect(await row("Ben Roy")).toHaveTextContent(/ben@example.com.*Kite Developer.*Match: 72.67 \/ 100.*Practice interview: 60 \/ 100.*New/);
  expect(await row("no-name@example.com")).toHaveTextContent(/Match: not assessed.*finished, not scored/);
  expect(await row("Cy")).toHaveTextContent("Practice interview: none yet");
  expect(screen.getByText("Best match first.")).toBeVisible();
  await user.selectOptions(screen.getByLabelText("Status"), "Rejected");
  expect(await screen.findByText("Nobody fits this choice.")).toBeVisible();
  await user.selectOptions(screen.getByLabelText("Job"), "Every job");
  await waitFor(() => expect(asked.at(-1)).toEqual({ job: undefined, status: "REJECTED" }));
  expect(asked[0]).toEqual({ job: "j1", status: undefined });
});

test("an administrator reads the resume and decides, and can undo it", async () => {
  const user = userEvent.setup();
  const sent: object[] = [];
  let current: object = {
    ...applicant, matched_skills: ["Python"], missing_required: ["Docker"],
    resume: { file_name: "ben.pdf", parsed_data: resumeDetail.parsed_data, skills: resumeDetail.skills },
  };
  mockApi({
    ...asAdmin, "GET /admin/applications/a1/": () => ({ data: current }),
    "PATCH /admin/applications/a1/": (request) => {
      sent.push(JSON.parse(request.data));
      return { data: (current = { ...current, ...JSON.parse(request.data) }) };
    },
  });
  renderApp("/admin/applications/a1");
  expect(await screen.findByRole("heading", { name: "Ben Roy" })).toBeVisible();
  expect(screen.getByRole("heading", { name: "Kite Shop" })).toBeVisible();
  expect(screen.getByText("Required, not found").nextElementSibling).toHaveTextContent("Docker");
  await user.click(screen.getByRole("button", { name: "Shortlist" }));
  expect(await screen.findByText("Applicant shortlisted")).toBeVisible();
  await user.click(await screen.findByRole("button", { name: "Undo the decision" }));
  await user.click(await screen.findByRole("button", { name: "Reject" }));
  expect(await screen.findByText("Rejected")).toBeVisible();
  expect(sent).toEqual([{ status: "SHORTLISTED" }, { status: "APPLIED" }, { status: "REJECTED" }]);
});
