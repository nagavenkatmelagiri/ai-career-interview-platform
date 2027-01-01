import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { getAccessToken, getRefreshToken } from "../auth/session";
import { mockApi, page, type Reply } from "../test/api";
import { interview, job, jobDetail, listGap, match, report, resume, resumeDetail } from "../test/data";
import { renderApp } from "../test/render";

const profile = {
  id: "u1", email: "asha@example.com", first_name: "Asha", last_name: "", target_title: null,
  experience_level: "JUNIOR", date_joined: "2026-01-01T00:00:00Z", email_confirmed: true, is_admin: false,
};
const lists = {
  "GET /auth/me": () => ({ data: profile }),
  "GET /resumes/": () => page([resume]),
  "GET /jobs/": () => page([job]),
  "GET /matches/": () => page([]),
  "GET /interviews/": () => page([]),
  "GET /applications/": () => page([]),
};
const resumeRoutes = {
  "GET /resumes/r1/status/": () => ({ data: resume }),
  "GET /resumes/r1/": () => ({ data: resumeDetail }),
  "GET /resumes/r1/suggested-jobs/": () => ({ data: { open_jobs: 0, suitable_jobs: 0, results: [] } }),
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

test("a visitor sees the start page, where every example is labelled and no server is asked", () => {
  const calls = mockApi({});
  renderApp("/", { loggedIn: false });
  expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Know why you match a job before you apply");
  expect(screen.getByText(/^Invented example: this person, resume, job and score are not real$/)).toBeVisible();
  for (const card of screen.getAllByRole("article")) expect(within(card).getByText("Invented example")).toBeVisible();
  expect(screen.getByRole("link", { name: "Log in" })).toHaveAttribute("href", "/login");
  for (const link of screen.getAllByRole("link", { name: "Check your resume" })) expect(link).toHaveAttribute("href", "/register");
  // Every link inside the page has a place to go to.
  for (const link of document.querySelectorAll<HTMLAnchorElement>("a[href^='#']")) {
    expect(document.querySelector(link.getAttribute("href")!)).not.toBeNull();
  }
  // Where the AI model runs depends on the hosting, so the page makes no promise about it.
  expect(document.body).not.toHaveTextContent(/same server|local AI|not sent|under a minute/i);
  expect(calls).toEqual([]);
});

test("a logged-in person goes from the start page to the dashboard", async () => {
  mockApi(lists);
  renderApp("/");
  expect(await screen.findByRole("heading", { name: "Welcome back, Asha" })).toBeVisible();
  expect(screen.queryByText(/Invented example/)).not.toBeInTheDocument();
});

test("login checks the fields, shows the server's answer and opens the dashboard", async () => {
  const user = userEvent.setup();
  let reply: Reply = { status: 401, data: { detail: "The email or password is incorrect.", code: "invalid_credentials" } };
  const calls = mockApi({ ...lists, "POST /auth/token": () => reply });
  renderApp("/dashboard", { loggedIn: false });

  await user.click(await screen.findByRole("button", { name: "Log in" }));
  expect(screen.getByText("Enter your email address.")).toBeVisible();
  await waitFor(() => expect(screen.getByLabelText("Email")).toHaveFocus());
  expect(calls).toEqual([]);

  await fillLogin(user);
  expect(await screen.findByRole("alert")).toHaveTextContent("The email or password is incorrect.");

  reply = { data: { access: "access-1", refresh: "refresh-1" } };
  await user.click(screen.getByRole("button", { name: "Log in" }));
  expect(await screen.findByRole("heading", { name: /^Welcome back/ })).toBeVisible();
  expect(await screen.findByRole("heading", { name: "Welcome back, Asha" })).toBeVisible();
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
  const agree = screen.getByRole("checkbox", { name: /^I am 18 or older. I agree to the terms of use/ });
  expect(agree).toHaveAccessibleDescription("Please tick this box to create an account.");
  await user.click(agree);

  await user.type(screen.getByLabelText("Password"), "-kites");
  await user.click(screen.getByRole("button", { name: "Create account" }));
  const email = screen.getByLabelText("Email");
  await waitFor(() => expect(email).toHaveAccessibleDescription("An account with this email already exists."));
  expect(email).toBeInvalid();

  reply = { status: 201, data: profile };
  await user.click(screen.getByRole("button", { name: "Create account" }));
  expect(await screen.findByRole("heading", { name: /^Welcome back/ })).toBeVisible();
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

test.each([
  ["cancels the login on the server", { status: 204 }],
  ["works when the server cannot be reached", { status: 503 }],
])("logging out forgets the tokens and all loaded data, and %s", async (_, answer) => {
  const cancelled: unknown[] = [];
  mockApi({ ...lists, "POST /auth/logout": ({ data, headers }) => {
    cancelled.push(JSON.parse(String(data)), headers.Authorization);
    return answer;
  } });
  const { queryClient } = renderApp("/dashboard");
  await screen.findByRole("heading", { name: "Welcome back, Asha" });
  await userEvent.click(screen.getByRole("button", { name: /Account and settings/ }));
  await userEvent.click(screen.getByRole("button", { name: "Log out" }));
  expect(await screen.findByRole("heading", { name: "Log in" })).toBeVisible();
  expect(screen.queryByText(/session has ended/)).not.toBeInTheDocument();
  expect([getAccessToken(), getRefreshToken()]).toEqual([null, null]);
  await waitFor(() => expect(cancelled).toEqual([{ refresh: "refresh-1" }, undefined]));
  expect(queryClient.getQueryCache().getAll()).toEqual([]);
});

test("the theme chosen in the settings is applied and remembered", async () => {
  const user = userEvent.setup();
  mockApi(lists);
  renderApp("/profile");
  expect(await screen.findByRole("radio", { name: "Light" })).toBeChecked();
  await user.click(screen.getByRole("radio", { name: "Dark" }));
  expect(document.documentElement).toHaveAttribute("data-theme", "dark");
  expect(localStorage.getItem("theme")).toBe("dark");
  await user.click(screen.getByRole("radio", { name: "Light" }));
  expect(document.documentElement).not.toHaveAttribute("data-theme");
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

test("a new person sees the first steps, and one failed list does not hide the other cards", async () => {
  mockApi({ ...lists, "GET /jobs/": () => page([]), "GET /interviews/": () => ({ status: 500 }), ...resumeRoutes });
  renderApp("/dashboard");
  const start = (await screen.findByRole("heading", { name: "Three steps to your first score" })).closest("section")!;
  expect(within(start).getByRole("heading", { name: "Upload your resume, done" })).toBeVisible();
  expect(within(start).getAllByRole("link").map((link) => link.textContent)).toEqual(["See the jobs"]); // Only the current step.
  expect(screen.getByText("No matches yet")).toBeVisible();
  expect(screen.getByText("No gaps to show yet")).toBeVisible();
  expect(screen.queryByText(/out of 100/)).not.toBeInTheDocument();
  const interviews = screen.getByRole("heading", { name: "Recent interviews" }).closest("section")!;
  expect(await within(interviews).findByRole("alert")).toHaveTextContent("The server could not complete the request");
});

test("without any data every card says what is missing", async () => {
  mockApi({ ...lists, "GET /resumes/": () => page([]), "GET /jobs/": () => page([]) });
  renderApp("/dashboard");
  expect(await screen.findByText("No matches yet")).toBeVisible();
  expect(await screen.findByText("No resumes yet")).toBeVisible();
  expect(await screen.findByText("No interviews yet")).toBeVisible();
  const start = (await screen.findByRole("heading", { name: "Three steps to your first score" })).closest("section")!;
  expect(within(start).getByRole("link", { name: "Upload a resume" })).toHaveAttribute("href", "/resumes");
});

test("the dashboard figures use the latest comparison of each job and leave missing scores out", async () => {
  const items = [
    match("new", { job_id: "j1", job_title: "Kite Developer", overall_score: 80.5, gaps: [listGap(["Docker"], true)] }),
    match("old", { job_id: "j1", job_title: "Kite Developer", overall_score: 10 }),
    match("b", { job_id: "j2", job_title: "Kite Tester", overall_score: 40, gaps: [listGap(["Docker"], true), listGap(["React"], false)] }),
    match("c", { job_id: "j3", job_title: "Kite Seller", overall_score: null }),
  ];
  mockApi({
    ...lists, ...resumeRoutes,
    "GET /matches/": () => page(items),
    "GET /interviews/": () => page([
      interview({ id: "i1", status: "COMPLETED", technical_score: 70 }),
      interview({ id: "i2", status: "COMPLETED", technical_score: 81 }),
      interview({ id: "i3", status: "COMPLETED", technical_score: null, interview_type: "BEHAVIORAL" }),
      interview({ id: "i4", status: "IN_PROGRESS", answered_count: 1 }),
    ]),
  });
  renderApp("/dashboard");
  const standing = await screen.findByRole("region", { name: "Where you stand" });
  expect(standing).toHaveTextContent("You match 2 jobs at 60.25 out of 100 on average"); // (80.5 + 40) / 2
  expect(standing).toHaveTextContent("Without a score and left out: 1 job.");
  await waitFor(() => expect(standing).toHaveTextContent("Skills found in your resume1"));
  expect(standing).toHaveTextContent("Best match, Kite Developer80.5");
  expect(standing).toHaveTextContent("Average technical score, 2 interviews75.5"); // The behavioural one has no score.

  expect(screen.getByText("Learn Docker")).toBeVisible();
  expect(screen.getByText("2 of your 3 compared jobs require it, and it was not found in the resume you compared.")).toBeVisible();
  const gaps = screen.getByRole("heading", { name: "Skills to learn" }).closest("section")!;
  expect(within(gaps).getAllByRole("listitem").map((row) => row.textContent)).toEqual([
    "Docker2 of 3 jobs, required by 2 and preferred by 0", "React1 of 3 jobs, required by 0 and preferred by 1",
  ]);
  expect(screen.getByText("1 of 2 questions answered")).toBeVisible();
  expect(screen.getByRole("link", { name: "Continue" })).toHaveAttribute("href", "/interviews/i4");
});

test("a match without a score is not shown as zero", async () => {
  mockApi({ ...lists, ...resumeRoutes, "GET /matches/": () => page([match("1", { overall_score: null }), match("2", { overall_score: 0 })]) });
  renderApp("/dashboard");
  const row = (name: string) => screen.getByRole("link", { name }).closest("li");
  await screen.findByRole("link", { name: "Job 1" });
  expect(row("Job 1")).toHaveTextContent("Not assessed");
  expect(row("Job 2")).toHaveTextContent("0 / 100");
  expect(screen.getByRole("heading", { name: "You match Job 2 at 0 out of 100" })).toBeVisible();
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

const suggestion = (id: number, values = {}) => ({
  job_id: `j${id}`, title: `Kite Job ${id}`, company: "Kite Co", location: null, overall_score: 90.4 - id,
  experience: "Not assessed: the job does not state a minimum.", matched_skills: ["Python"], missing_required: [], ...values,
});

test("a resume starts with its main facts and the jobs that fit, and a job opens its report", async () => {
  const user = userEvent.setup();
  const position = { heading: "x", start: "2020-01", end: null, months: 30, description: [] };
  const parsed_data = {
    ...resumeDetail.parsed_data!, total_experience_months: 30,
    experience: [
      { ...position, title: "Kite Tester", organization: "Old Co", is_current: false },
      { ...position, title: "Kite Engineer", organization: "Kite Co", is_current: true }],
    education: [{ degree: "BTech", institution: "Kite College", start: null, end: null, grade: null, text: ["BTech"] }],
  };
  const results = [
    suggestion(1, { missing_required: ["Docker"], experience: "The resume shows 2 years 6 months; the job asks for 3 years." }),
    ...[2, 3, 4, 5, 6].map((id) => suggestion(id))];
  let works = false;
  const calls = mockApi({
    ...lists, ...resumeRoutes, ...jobRoutes,
    "GET /resumes/r1/": () => ({ data: { ...resumeDetail, parsed_data } }),
    "GET /resumes/r1/suggested-jobs/": () => ({ data: { open_jobs: 9, suitable_jobs: 6, results } }),
    "POST /jobs/j1/match/r1/": () => (works ? { data: report } : { status: 409, data: { detail: "This job is closed.", code: "job_closed" } }),
    "GET /jobs/j1/match/r1/": () => ({ data: report }),
  });
  renderApp("/resumes/r1");
  const fact = async (label: string) => (await screen.findByText(label)).nextElementSibling;
  expect(await fact("Work experience")).toHaveTextContent("2 years 6 months");
  expect(await fact("Current role")).toHaveTextContent("Kite Engineer, Kite Co");
  expect(await fact("Main skill areas")).toHaveTextContent("Programming languages (1)");
  expect(screen.getAllByText("BTech, Kite College")[0]).toBeVisible();

  expect(await screen.findByText("6 of 9 open jobs ask for skills in your resume.")).toBeVisible();
  const first = screen.getByRole("link", { name: "Kite Job 1" }).closest("li")!;
  expect(first).toHaveTextContent(/89 out of 100.*You have:.*Python.*Required, not found:.*Docker.*the job asks for 3 years/);
  const second = screen.getByRole("link", { name: "Kite Job 2" }).closest("li")!;
  expect(second).toHaveTextContent("Every required skill was found in your resume.");
  expect(second).not.toHaveTextContent("Not assessed");
  expect(within(second).getByRole("link", { name: "Practise for Kite Job 2" })).toHaveAttribute("href", "/interviews/new?resume=r1&job=j2");
  expect(screen.queryByText("Kite Job 6")).not.toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Show all 6" }));
  expect(screen.getByText("Kite Job 6")).toBeVisible();

  await user.click(screen.getByRole("button", { name: "See the full match for Kite Job 1" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("This job is closed.");
  works = true;
  await user.click(screen.getByRole("button", { name: "See the full match for Kite Job 1" }));
  expect(await screen.findByRole("heading", { name: "Match report" })).toBeVisible();
  expect(calls.filter((call) => call.startsWith("POST"))).toHaveLength(2);
});

test.each([
  [0, "Jobs appear here as soon as an administrator adds them."],
  [1, "No open job asks for a technical skill found in this resume."],
])("with %i open jobs and none that fits, the resume page says so", async (open_jobs, text) => {
  mockApi({
    ...lists, ...resumeRoutes,
    "GET /resumes/r1/suggested-jobs/": () => ({ data: { open_jobs, suitable_jobs: 0, results: [] } }),
  });
  renderApp("/resumes/r1");
  expect(await screen.findByText(text)).toBeVisible();
});

test("a failed resume shows the reason", async () => {
  const failed = { ...resume, status: "FAILED", ready_to_match: false, error: { code: "no_text", message: "No readable text." } };
  mockApi({
    ...lists, "GET /resumes/r1/status/": () => ({ data: failed }),
    "GET /resumes/r1/": () => ({ data: { ...resumeDetail, ...failed, parsed_data: null, skills: [] } }),
  });
  renderApp("/resumes/r1");
  expect(await screen.findByRole("alert")).toHaveTextContent("No readable text.");
  expect(screen.queryByRole("button", { name: "Try again" })).not.toBeInTheDocument(); // The file is the problem.
  expect(screen.queryByRole("button", { name: "Compare" })).not.toBeInTheDocument();
});

test("a failed analysis stops the polling, keeps what was read, and a retry continues", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  try {
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
    const waiting = { ...resume, ready_to_match: false, can_retry: false };
    const failed = {
      ...waiting, status: "FAILED", can_retry: true,
      error: { code: "analysis_failed", message: "Your resume was read, but finding its skills failed." },
    };
    let status: object = waiting;
    const calls = mockApi({
      ...lists,
      "GET /resumes/r1/status/": () => ({ data: status }),
      "GET /resumes/r1/": () => ({ data: resumeDetail }),
      "POST /resumes/r1/retry/": () => ({ data: (status = waiting) }),
    });
    const checks = () => calls.filter((call) => call.endsWith("/status/")).length;
    renderApp("/resumes/r1");
    expect(await screen.findByText(/Finding skills/)).toBeVisible();

    status = failed;
    await vi.advanceTimersByTimeAsync(35_000);
    expect(await screen.findByRole("alert")).toHaveTextContent("finding its skills failed");
    expect(screen.getByText("Failed")).toBeVisible();
    expect(screen.getByRole("heading", { name: "Kite Shop" })).toBeVisible();
    expect(screen.queryByText(/Finding skills/)).not.toBeInTheDocument();
    const stopped = checks();
    await vi.advanceTimersByTimeAsync(20_000);
    expect(checks()).toBe(stopped);

    await user.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText(/Finding skills/)).toBeVisible();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.queryByText(/taking longer than usual/)).not.toBeInTheDocument();

    status = { ...resume, can_retry: false };
    await vi.advanceTimersByTimeAsync(6_000);
    expect(await screen.findByText("Skills found (1)")).toBeVisible();
    expect(calls.filter((call) => call.startsWith("POST"))).toEqual(["POST /resumes/r1/retry/"]);
  } finally {
    vi.useRealTimers();
  }
});

test("a retry that is refused says why", async () => {
  const failed = {
    ...resume, status: "FAILED", ready_to_match: false, can_retry: true,
    error: { code: "stalled", message: "Processing stopped before it was finished." },
  };
  mockApi({
    ...lists, "GET /resumes/r1/status/": () => ({ data: failed }),
    "GET /resumes/r1/": () => ({ data: { ...resumeDetail, ...failed } }),
    "POST /resumes/r1/retry/": () => ({ status: 429, headers: { "retry-after": "600" } }),
  });
  renderApp("/resumes/r1");
  await userEvent.click(await screen.findByRole("button", { name: "Try again" }));
  expect(await screen.findByText("Too many attempts. Please try again in 10 minutes.")).toBeVisible();
  expect(screen.getByText("Processing stopped before it was finished.")).toBeVisible();
  expect(screen.getByRole("button", { name: "Try again" })).toBeEnabled();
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
  expect(screen.getByText("Resume deleted")).toBeVisible();
  expect(calls).toContain("DELETE /resumes/r1/");
});

// --- Jobs -------------------------------------------------------------------

test("people see the open jobs, but cannot add or delete a shared one", async () => {
  mockApi({ ...lists, ...jobRoutes, "GET /jobs/": () => page([job, { ...job, id: "j2", title: "My own job", is_shared: false }]) });
  const { unmount } = renderApp("/jobs");
  expect(await screen.findByRole("link", { name: /Kite Developer/ })).toHaveAttribute("href", "/jobs/j1");
  expect(screen.getByText("Only you can see this").closest("li")).toHaveTextContent("My own job");
  expect(screen.queryByLabelText("Job title")).not.toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "Manage jobs" })).not.toBeInTheDocument();
  unmount();

  renderApp("/jobs/j1");
  expect(await screen.findByText("Minimum experience: 3 years")).toBeVisible();
  expect(await screen.findByRole("button", { name: "Compare" })).toBeVisible();
  expect(screen.queryByRole("button", { name: "Delete" })).not.toBeInTheDocument();
});

test("a job added by the person can still be deleted", async () => {
  const user = userEvent.setup();
  const calls = mockApi({
    ...lists, ...jobRoutes, "GET /jobs/j1/": () => ({ data: { ...jobDetail, is_shared: false } }),
    "DELETE /jobs/j1/": () => ({ status: 204 }),
  });
  renderApp("/jobs/j1");
  await user.click(await screen.findByRole("button", { name: "Delete" }));
  await user.click(screen.getByRole("button", { name: "Delete job" }));
  expect(await screen.findByRole("heading", { name: "Open jobs" })).toBeVisible();
  expect(calls).toContain("DELETE /jobs/j1/");
});

test("a closed job says so and offers nothing new", async () => {
  mockApi({ ...lists, ...jobRoutes, "GET /jobs/j1/": () => ({ data: { ...jobDetail, is_open: false } }) });
  renderApp("/jobs/j1");
  expect(await screen.findByText(/^This job is closed/)).toBeVisible();
  expect(screen.queryByRole("button", { name: "Compare" })).not.toBeInTheDocument();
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
  expect(score).toHaveTextContent("1 of the 4 things this job asks for were found in your resume.");
  expect(score).toHaveTextContent("ExperienceNot assessedNot assessed: no minimum.");
  expect(score).toHaveTextContent("The score covers the other parts only.");

  const matched = screen.getByRole("heading", { name: "Found in your resume (1)" }).closest("section")!;
  expect(matched).toHaveTextContent("PostgreSQL or MySQL");
  expect(matched).toHaveTextContent("Met by MySQL");
  expect(matched).toHaveTextContent("“Used MySQL daily”");
  expect(matched.querySelector("mark")).toHaveTextContent(/^MySQL$/);

  const gaps = screen.getByRole("heading", { name: "Learn these, in this order (3)" }).closest("section")!;
  const rows = within(gaps).getAllByRole("listitem").map((row) => row.textContent);
  expect(rows[0]).toMatch(/^1ReactRequired/);
  expect(rows[1]).toMatch(/^2FlaskRequiredYou have something similar: Django/);
  expect(rows[2]).toMatch(/^3DockerPreferred/);
});

test("a long list of found skills opens on request, and practising keeps the pair", async () => {
  const user = userEvent.setup();
  const skills = Array.from({ length: 8 }, (_, index) => ({ ...report.matched_skills[0], skill: `Skill ${index + 1}` }));
  const other = { ...job, id: "j2", title: "Newer job" };
  mockApi({
    ...lists, ...jobRoutes, ...resumeRoutes, "GET /jobs/": () => page([other, job]),
    "GET /jobs/j1/match/r1/": () => ({ data: { ...report, matched_skills: skills } }),
  });
  renderApp("/matches/j1/r1");
  await user.click(await screen.findByRole("button", { name: "Show 2 more" }));
  expect(screen.getByText("Skill 8")).toBeVisible();
  expect(screen.queryByRole("button", { name: /^Show/ })).not.toBeInTheDocument();
  await user.click(screen.getByRole("link", { name: "Practise for this job" }));
  expect(await screen.findByLabelText("Job")).toHaveValue("j1"); // Not the newest one.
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

test("the match list shows scores, never a bar without one, and moves between pages", async () => {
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
  const row = (name: string) => screen.getByRole("link", { name }).closest("li")!;
  await screen.findByRole("link", { name: "Job 1" });
  expect(row("Job 1")).toHaveTextContent("50 / 100");
  expect(row("Job 1").querySelectorAll(".bg-pine")).toHaveLength(1);
  expect(row("Job 2")).toHaveTextContent("Not assessed");
  expect(row("Job 2").querySelectorAll(".bg-pine")).toHaveLength(0);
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
