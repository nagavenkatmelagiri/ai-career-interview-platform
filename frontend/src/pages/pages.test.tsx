import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { getAccessToken, getRefreshToken } from "../auth/session";
import { mockApi, page, type Reply } from "../test/api";
import { job, jobDetail, listGap, match, report, resume, resumeDetail } from "../test/data";
import { renderApp } from "../test/render";

const profile = {
  id: "u1", email: "asha@example.com", first_name: "Asha", last_name: "", target_title: null,
  experience_level: "JUNIOR", date_joined: "2026-01-01T00:00:00Z",
};
const lists = {
  "GET /auth/me": () => ({ data: profile }),
  "GET /resumes/": () => page([resume]),
  "GET /jobs/": () => page([job]),
  "GET /matches/": () => page([]),
  "GET /interviews/": () => page([]),
};
const resumeRoutes = {
  "GET /resumes/r1/status/": () => ({ data: resume }),
  "GET /resumes/r1/": () => ({ data: resumeDetail }),
};
const jobRoutes = {
  "GET /jobs/j1/status/": () => ({ data: job }),
  "GET /jobs/j1/": () => ({ data: jobDetail }),
};
const expired: Reply = { status: 401, data: { detail: "Token expired.", code: "token_not_valid" } };

async function fillLogin(user = userEvent.setup()) {
  await user.type(screen.getByLabelText("Email"), "asha@example.com");
  await user.type(screen.getByLabelText("Password"), "kites-are-fun");
  await user.click(screen.getByRole("button", { name: "Log in" }));
}

// --- Accounts ---------------------------------------------------------------

test("login checks the fields, shows the server's answer and opens the dashboard", async () => {
  const user = userEvent.setup();
  let reply: Reply = { status: 401, data: { detail: "The email or password is incorrect.", code: "invalid_credentials" } };
  const calls = mockApi({ ...lists, "POST /auth/token": () => reply });
  renderApp("/", { loggedIn: false });

  await user.click(await screen.findByRole("button", { name: "Log in" }));
  expect(screen.getByText("Enter your email address.")).toBeVisible();
  await waitFor(() => expect(screen.getByLabelText("Email")).toHaveFocus());
  expect(calls).toEqual([]);

  await fillLogin(user);
  expect(await screen.findByRole("alert")).toHaveTextContent("The email or password is incorrect.");

  reply = { data: { access: "access-1", refresh: "refresh-1" } };
  await user.click(screen.getByRole("button", { name: "Log in" }));
  expect(await screen.findByRole("heading", { name: "Dashboard" })).toBeVisible();
  expect(await screen.findByText("Welcome back, Asha.")).toBeVisible();
});

test("registration shows the server's field errors, then logs in", async () => {
  const user = userEvent.setup();
  let reply: Reply = { status: 400, data: { email: ["An account with this email already exists."] } };
  mockApi({ ...lists, "POST /auth/register": () => reply, "POST /auth/token": () => ({ data: { access: "a", refresh: "r" } }) });
  renderApp("/register", { loggedIn: false });

  await user.type(screen.getByLabelText("Email"), "asha@example.com");
  await user.type(screen.getByLabelText("Password"), "12345678");
  await user.click(screen.getByRole("button", { name: "Create account" }));
  expect(screen.getByText("Use more than just numbers.")).toBeVisible();

  await user.type(screen.getByLabelText("Password"), "-kites");
  await user.click(screen.getByRole("button", { name: "Create account" }));
  const email = screen.getByLabelText("Email");
  await waitFor(() => expect(email).toHaveAccessibleDescription("An account with this email already exists."));
  expect(email).toBeInvalid();

  reply = { status: 201, data: profile };
  await user.click(screen.getByRole("button", { name: "Create account" }));
  expect(await screen.findByRole("heading", { name: "Dashboard" })).toBeVisible();
});

test("an expired session asks for a login and returns to the same page", async () => {
  let works = false;
  mockApi({
    ...lists, ...resumeRoutes,
    "GET /resumes/r1/status/": () => (works ? { data: resume } : expired),
    "POST /auth/token/refresh": () => expired,
    "POST /auth/token": () => ({ data: { access: "access-2", refresh: "refresh-2" } }),
  });
  renderApp("/resumes/r1");
  expect(await screen.findByText("Your session has ended. Please log in again.")).toBeVisible();
  works = true;
  await fillLogin();
  expect(await screen.findByRole("heading", { name: "asha.pdf" })).toBeVisible();
});

test("logging out forgets the tokens and all loaded data", async () => {
  mockApi(lists);
  const { queryClient } = renderApp("/");
  await screen.findByText("Welcome back, Asha.");
  await userEvent.click(screen.getByRole("button", { name: "Log out" }));
  expect(await screen.findByRole("heading", { name: "Log in" })).toBeVisible();
  expect(screen.queryByText(/session has ended/)).not.toBeInTheDocument();
  expect([getAccessToken(), getRefreshToken()]).toEqual([null, null]);
  expect(queryClient.getQueryCache().getAll()).toEqual([]);
});

test("the profile can be saved and the password changed", async () => {
  const user = userEvent.setup();
  const sent: unknown[] = [];
  let passwordReply: Reply = { status: 400, data: { current_password: ["The current password is incorrect."] } };
  mockApi({
    ...lists,
    "PATCH /auth/me": (request) => {
      sent.push(JSON.parse(request.data));
      return { data: { ...profile, target_title: "Kite Engineer" } };
    },
    "POST /auth/password": () => passwordReply,
  });
  renderApp("/profile");
  await user.type(await screen.findByLabelText("Target job title"), "Kite Engineer");
  await user.click(screen.getByRole("button", { name: "Save changes" }));
  expect(await screen.findByText("Your details are saved.")).toBeVisible();
  expect(sent).toEqual([{ first_name: "Asha", last_name: "", target_title: "Kite Engineer", experience_level: "JUNIOR" }]);
  expect(screen.getByLabelText("Email")).toHaveAttribute("readonly");

  await user.type(screen.getByLabelText("Current password"), "kites-are-fun");
  await user.type(screen.getByLabelText("New password"), "kites-are-better");
  await user.type(screen.getByLabelText("Repeat the new password"), "kites");
  await user.click(screen.getByRole("button", { name: "Change password" }));
  expect(screen.getByText("The two passwords are different.")).toBeVisible();

  await user.type(screen.getByLabelText("Repeat the new password"), "-are-better");
  await user.click(screen.getByRole("button", { name: "Change password" }));
  expect(await screen.findByText("The current password is incorrect.")).toBeVisible();

  passwordReply = { data: { access: "access-2", refresh: "refresh-2" } };
  await user.click(screen.getByRole("button", { name: "Change password" }));
  expect(await screen.findByText(/Your password is changed/)).toBeVisible();
  expect([getAccessToken(), getRefreshToken()]).toEqual(["access-2", "refresh-2"]);
});

// --- Dashboard --------------------------------------------------------------

test("the dashboard shows empty states, and one failed list does not hide the others", async () => {
  mockApi({
    ...lists, "GET /resumes/": () => page([]), "GET /jobs/": () => ({ status: 500 }),
  });
  renderApp("/");
  expect(await screen.findByText("No matches yet")).toBeVisible();
  expect(await screen.findByText("No resumes yet")).toBeVisible();
  expect((await screen.findAllByRole("alert"))[0]).toHaveTextContent("The server could not complete the request");
});

test("a match without a score is not shown as zero", async () => {
  mockApi({ ...lists, "GET /matches/": () => page([match("1", { overall_score: null }), match("2", { overall_score: 0 })]) });
  renderApp("/");
  const row = (name: string) => screen.getByRole("link", { name }).closest("li");
  await screen.findByRole("link", { name: "Job 1" });
  expect(row("Job 1")).toHaveTextContent("Not assessed");
  expect(row("Job 2")).toHaveTextContent("0 / 100");
});

// --- Resumes ----------------------------------------------------------------

test("a wrong file is refused before sending, and the server's reason is shown", async () => {
  const user = userEvent.setup({ applyAccept: false });
  const calls = mockApi({
    ...lists, "POST /resumes/": () => ({ status: 400, data: { detail: "No readable text was found.", code: "no_text" } }),
  });
  renderApp("/resumes");
  await user.upload(await screen.findByLabelText("Resume file"), new File(["x"], "cv.txt"));
  expect(screen.getByRole("alert")).toHaveTextContent("Choose a PDF or DOCX file.");
  expect(calls).not.toContain("POST /resumes/");
  await user.upload(screen.getByLabelText("Resume file"), new File(["x"], "cv.pdf"));
  expect(await screen.findByText("No readable text was found.")).toBeVisible();
});

test("a dropped file is uploaded and opened", async () => {
  let sent: unknown;
  mockApi({
    ...lists, ...resumeRoutes,
    "POST /resumes/": (request) => {
      sent = (request.data as FormData).get("file");
      return { status: 201, data: resume };
    },
  });
  renderApp("/resumes");
  const file = new File(["x"], "asha.pdf");
  fireEvent.drop(await screen.findByText(/Drop your resume here/), { dataTransfer: { files: [file] } });
  expect(await screen.findByRole("heading", { name: "asha.pdf" })).toBeVisible();
  expect(sent).toMatchObject({ name: "asha.pdf" });
});

test("progress is polled until the resume is ready, then polling stops", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  try {
    let status = { ...resume, status: "PENDING", ready_to_match: false };
    const calls = mockApi({
      ...lists,
      "GET /resumes/r1/status/": () => ({ data: status }),
      "GET /resumes/r1/": () => ({ data: status.ready_to_match ? resumeDetail : { ...resumeDetail, parsed_data: null, skills: [] } }),
    });
    const checks = () => calls.filter((call) => call.endsWith("/status/")).length;
    renderApp("/resumes/r1");
    expect(await screen.findByText(/Reading the resume/)).toBeVisible();
    await vi.advanceTimersByTimeAsync(35_000);
    expect(checks()).toBeGreaterThan(3);
    expect(screen.getByText(/taking longer than usual/)).toBeVisible();

    status = { ...resume };
    await vi.advanceTimersByTimeAsync(6_000);
    expect(await screen.findByText("Skills found (1)")).toBeVisible();
    const finished = checks();
    await vi.advanceTimersByTimeAsync(20_000);
    expect(checks()).toBe(finished);
  } finally {
    vi.useRealTimers();
  }
});

test("polling stops when the page is left", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  try {
    const waiting = { ...resume, status: "PENDING", ready_to_match: false };
    const calls = mockApi({ ...lists, ...resumeRoutes, "GET /resumes/r1/status/": () => ({ data: waiting }) });
    const { unmount } = renderApp("/resumes/r1");
    await screen.findByText(/Reading the resume/);
    unmount();
    const before = calls.length;
    await vi.advanceTimersByTimeAsync(20_000);
    expect(calls).toHaveLength(before);
  } finally {
    vi.useRealTimers();
  }
});

test("resume text is never treated as HTML, and only web links are clickable", async () => {
  mockApi({ ...lists, ...resumeRoutes });
  const { container } = renderApp("/resumes/r1");
  expect(await screen.findByText("<img src=x onerror=alert(1)> Kite engineer")).toBeVisible();
  expect(container.querySelector("img[src=x]")).toBeNull();
  const link = screen.getByRole("link", { name: /linkedin/ });
  expect(link).toHaveAttribute("rel", "noopener noreferrer");
  expect(screen.getByText("javascript:alert(1)").closest("a")).toBeNull();
  expect(screen.getByText("github.com/asha-example").closest("a")).toBeNull();
  // Fields that old resumes do not have are simply left out.
  expect(screen.getByRole("heading", { name: "Kite Shop" })).toBeVisible();
  expect(screen.getByText("No work experience was found.")).toBeVisible();
});

test("a failed resume shows the reason", async () => {
  const failed = { ...resume, status: "FAILED", ready_to_match: false, error: { code: "no_text", message: "No readable text." } };
  mockApi({
    ...lists, "GET /resumes/r1/status/": () => ({ data: failed }),
    "GET /resumes/r1/": () => ({ data: { ...resumeDetail, ...failed, parsed_data: null, skills: [] } }),
  });
  renderApp("/resumes/r1");
  expect(await screen.findByRole("alert")).toHaveTextContent("No readable text.");
  expect(screen.queryByRole("button", { name: "Compare" })).not.toBeInTheDocument();
});

test("deleting asks first and says that it is permanent", async () => {
  const user = userEvent.setup();
  const calls = mockApi({ ...lists, ...resumeRoutes, "DELETE /resumes/r1/": () => ({ status: 204 }) });
  renderApp("/resumes/r1");
  await user.click(await screen.findByRole("button", { name: "Delete" }));
  expect(screen.getByRole("dialog", { name: "Delete this resume?" })).toHaveTextContent("erased permanently");
  await user.click(screen.getByRole("button", { name: "Cancel" }));
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  expect(calls).not.toContain("DELETE /resumes/r1/");

  await user.click(screen.getByRole("button", { name: "Delete" }));
  await user.click(screen.getByRole("button", { name: "Delete resume" }));
  expect(await screen.findByRole("heading", { name: "Resumes" })).toBeVisible();
  expect(calls).toContain("DELETE /resumes/r1/");
});

// --- Jobs -------------------------------------------------------------------

test("a job is checked, sent with its line breaks and opened", async () => {
  const user = userEvent.setup();
  const sent: { text: string }[] = [];
  mockApi({
    ...lists, ...jobRoutes,
    "POST /jobs/": (request) => {
      sent.push(JSON.parse(request.data));
      return { status: 201, data: job };
    },
  });
  renderApp("/jobs");
  await user.click(await screen.findByRole("button", { name: "Add job" }));
  expect(screen.getByText("Enter a job title.")).toBeVisible();
  expect(screen.getByText(/too short to analyze/)).toBeVisible();

  const text = `We build kites.\n- React\n- ${"Docker ".repeat(10)}`;
  await user.type(screen.getByLabelText("Job title"), "Kite Developer");
  fireEvent.change(screen.getByLabelText("Job description"), { target: { value: text } });
  await user.click(screen.getByRole("button", { name: "Add job" }));
  expect(await screen.findByRole("heading", { name: "Kite Developer" })).toBeVisible();
  expect(sent[0].text).toBe(text);
});

test("a job shows required and preferred skills and what was assumed", async () => {
  mockApi({ ...lists, ...jobRoutes });
  renderApp("/jobs/j1");
  expect(await screen.findByText("Minimum experience: 3 years")).toBeVisible();
  const required = screen.getByRole("heading", { name: "Required (1)" }).parentElement!;
  expect(required).toHaveTextContent("React or Angular");
  expect(within(required).getByText("Assumed required")).toBeVisible();
  expect(screen.getByRole("heading", { name: "Preferred (1)" }).parentElement).toHaveTextContent("Docker");
});

// --- Matches and gaps ---------------------------------------------------------

test("a comparison opens its report", async () => {
  const user = userEvent.setup();
  let reply: Reply = { status: 409, data: { detail: "The job is still being analyzed.", code: "job_processing" } };
  mockApi({ ...lists, ...jobRoutes, ...resumeRoutes, "POST /jobs/j1/match/r1/": () => reply, "GET /jobs/j1/match/r1/": () => ({ data: report }) });
  renderApp("/matches");
  await user.click(await screen.findByRole("button", { name: "Compare" }));
  expect(await screen.findByText("The job is still being analyzed.")).toBeVisible();
  reply = { data: report };
  await user.click(screen.getByRole("button", { name: "Compare" }));
  expect(await screen.findByRole("heading", { name: "Match report" })).toBeVisible();
});

test("the report explains the score, the proof and the gaps in order", async () => {
  mockApi({ ...lists, ...jobRoutes, ...resumeRoutes, "GET /jobs/j1/match/r1/": () => ({ data: report }) });
  renderApp("/matches/j1/r1");
  const score = (await screen.findByRole("heading", { name: "Overall score" })).closest("section")!;
  expect(score).toHaveTextContent("72.67 / 100");
  expect(score).toHaveTextContent("ExperienceNot assessedNot assessed: no minimum.");
  expect(score).toHaveTextContent("The score covers the other parts only.");

  const matched = screen.getByRole("heading", { name: "Matched skills (1)" }).closest("section")!;
  expect(matched).toHaveTextContent("PostgreSQL or MySQL");
  expect(matched).toHaveTextContent("Met by: MySQL");
  expect(matched).toHaveTextContent("Used MySQL daily");

  const gaps = screen.getByRole("heading", { name: "Gaps (3)" }).closest("section")!;
  const rows = within(gaps).getAllByRole("listitem").map((row) => row.textContent);
  expect(rows[0]).toMatch(/^ReactRequired/);
  expect(rows[1]).toMatch(/^FlaskRequiredYou have something similar: Django/);
  expect(rows[2]).toMatch(/^DockerPreferred/);
});

test("a report without any score says so", async () => {
  const part = { points: null, maximum: null, explanation: "Not assessed." };
  const data = { ...report, overall_score: null, parts: { technical: part, experience: part, soft: part }, notes: ["No score: no technical skills."] };
  mockApi({ ...lists, ...jobRoutes, ...resumeRoutes, "GET /jobs/j1/match/r1/": () => ({ data }) });
  renderApp("/matches/j1/r1");
  const score = (await screen.findByRole("heading", { name: "Overall score" })).closest("section")!;
  expect(score).toHaveTextContent("No score: no technical skills.");
  expect(score).not.toHaveTextContent("/ 100");
});

test("the history explains a missing chart and moves between pages", async () => {
  const user = userEvent.setup();
  const pages: unknown[] = [];
  mockApi({
    ...lists,
    "GET /matches/": (request) => {
      pages.push(request.params.page);
      return page([match("1"), match("2", { overall_score: null })], 11);
    },
  });
  renderApp("/matches");
  expect(await screen.findByText("Not enough scores for a chart")).toBeVisible();
  expect(screen.getByText(/Left out because they have no score: 1/)).toBeVisible();
  expect(screen.getByRole("button", { name: "Previous" })).toBeDisabled();
  await user.click(screen.getByRole("button", { name: "Next" }));
  expect(await screen.findByText("Page 2 of 2")).toBeVisible();
  expect(pages).toEqual([1, 2]);
});

test("skill gaps are counted across every page of matches and can be filtered", async () => {
  const user = userEvent.setup();
  mockApi({
    ...lists,
    "GET /matches/": (request) =>
      request.params.page === 1
        ? { data: { ...page([match("1", { gaps: [listGap(["Docker"], true)] })]).data, next: "more" } }
        : page([match("2", { gaps: [listGap(["Docker"], false), listGap(["React", "Angular"], true)] })]),
  });
  renderApp("/gaps");
  expect(await screen.findByText(/Based on 2 jobs, using the latest comparison for each. 2 gaps found./)).toBeVisible();
  const docker = screen.getByRole("row", { name: /Docker/ });
  expect(within(docker).getByRole("link", { name: "Job 1" })).toHaveAttribute("href", "/matches/job-1/r1");
  expect(docker).toHaveTextContent("Docker1 jobJob 11 jobJob 2");

  await user.selectOptions(screen.getByLabelText("Show gaps for"), "Job 1");
  expect(screen.getByText(/Based on 1 job, using/)).toBeVisible();
  expect(screen.queryByText("React or Angular")).not.toBeInTheDocument();
  expect(screen.getByText("Not enough jobs for a chart")).toBeVisible();
});

test("an unknown address and a missing item have their own messages", async () => {
  mockApi({ ...lists, "GET /jobs/x/status/": () => ({ status: 404, data: { detail: "Not found.", code: "not_found" } }) });
  const { unmount } = renderApp("/nowhere");
  expect(await screen.findByRole("heading", { name: "Page not found" })).toBeVisible();
  unmount();
  renderApp("/jobs/x");
  expect(await screen.findByRole("alert")).toHaveTextContent("Not found.");
});

test("an account is deleted only with the right password", async () => {
  const user = userEvent.setup();
  const sent: unknown[] = [];
  let reply: Reply = { status: 400, data: { password: ["The password is incorrect."] } };
  mockApi({
    ...lists,
    "POST /auth/me/delete": (request) => {
      sent.push(JSON.parse(request.data));
      return reply;
    },
  });
  renderApp("/profile");
  await user.click(await screen.findByRole("button", { name: "Delete account" }));
  expect(screen.getByRole("dialog")).toHaveTextContent("erased permanently");
  await user.click(screen.getByRole("button", { name: "Delete everything" }));
  expect(screen.getByText("Enter your password.")).toBeVisible();
  expect(sent).toEqual([]);

  await user.type(screen.getByLabelText("Your password"), "wrong");
  await user.click(screen.getByRole("button", { name: "Delete everything" }));
  expect(await screen.findByText("The password is incorrect.")).toBeVisible();
  reply = { status: 204 };
  await user.click(screen.getByRole("button", { name: "Delete everything" }));
  expect(await screen.findByRole("button", { name: "Log in" })).toBeVisible();
  expect(sessionStorage.getItem("refresh_token")).toBeNull();
});
