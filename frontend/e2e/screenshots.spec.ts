// Takes pictures of every page with invented data. Runs only when SCREENSHOT_DIR is set.
import path from "node:path";
import { expect, test, type Page } from "@playwright/test";
import { addJob, addTechnicalQuestion, answerQuestion, chooseInAccountMenu, clearRateLimits, compare, linkFromEmail, newAccount, openPage, readJob, register, startInterview, uploadResume } from "./helpers";

const folder = process.env.SCREENSHOT_DIR;
test.skip(!folder, "Set SCREENSHOT_DIR to take screenshots");
test.beforeEach(clearRateLimits);
test.use({ deviceScaleFactor: 2 });

const DESKTOP = { width: 1280, height: 800 };
const PHONE = { width: 390, height: 844 };

// The model words the questions, so these answers fit the topic rather than one exact question.
const ANSWERS: Record<string, string> = {
  "Movie Recommendation System": "Docker gives the same environment on my laptop and in production, so the model behaves the same. " +
    "On AWS I can add more instances when traffic grows. The user and item matrix is large, so I keep it sparse to save memory.",
  Python: "Python is easy to read and has many libraries. Lists can be changed but tuples cannot. " +
    "Because of the global interpreter lock, threads do not speed up heavy calculations, so I use processes for those.",
  Django: "The ORM is lazy, so a loop over related objects can run one query per row. I use select_related and prefetch_related " +
    "to load them together. I also add indexes and cache results that are read often.",
  PostgreSQL: "I run EXPLAIN ANALYZE to see the query plan. An index lets the database find rows without reading the whole table, " +
    "but it makes writes slower. I also select only the columns I need.",
  Docker: "An image is a read-only template and a container is a running copy of it. Containers share the host kernel, so they are " +
    "lighter than virtual machines. Data that must stay belongs in a volume.",
  Kubernetes: "Kubernetes runs containers on many machines. It restarts containers that crash and can add more copies when load grows. " +
    "A service gives a group of pods one stable address.",
  Redis: "Redis keeps data in memory, so reads are very fast. Keys can have an expiry time. Cached values can become out of date.",
};
const OTHER_ANSWER = "I would measure first, keep the design simple, write automated tests and watch for errors after each release.";

async function technicalAnswer(page: Page): Promise<string> {
  for (const [topic, answer] of Object.entries(ANSWERS)) {
    if (await page.locator("main").getByText(topic, { exact: true }).count()) return answer;
  }
  return OTHER_ANSWER;
}

test("screenshots", async ({ page }) => {
  async function capture(name: string, view = page) {
    await expect(view.locator("main [role=status]", { hasText: "Loading" })).toHaveCount(0);
    for (const [size, viewport] of Object.entries({ desktop: DESKTOP, phone: PHONE })) {
      await view.setViewportSize(viewport);
      await view.waitForTimeout(400);
      await view.screenshot({ path: path.join(folder ?? "", `${name}-${size}.png`), fullPage: true, animations: "disabled" }); // Shows the end of each animation.
    }
    await view.setViewportSize(DESKTOP);
  }

  await page.goto("/");
  await capture("0-landing");
  await page.goto("/login");
  await capture("1-login");
  await page.goto("/register");
  await capture("1-register");
  await page.goto("/privacy");
  await capture("16-privacy");
  await page.goto("/terms");
  await capture("16-terms");
  const maya = newAccount("maya");
  await register(page, maya, "Maya");
  await capture("2-dashboard-empty");
  await page.goto(await linkFromEmail(maya, "confirm-email"));
  await page.getByRole("button", { name: "Confirm my address" }).click();
  await page.getByRole("link", { name: "Go to the dashboard" }).click();
  await uploadResume(page);
  await addJob(page, "Backend Developer", "Northwind", readJob("backend_developer"));
  await capture("5-job-details");
  await openPage(page, "Resumes");
  await page.getByRole("link", { name: "single_column.pdf" }).click();
  await expect(page.getByRole("heading", { name: "Backend Developer" }).first()).toBeVisible();
  await capture("4-resume-profile");
  await openPage(page, "Jobs");
  await page.getByRole("link", { name: "Backend Developer" }).first().click();
  await compare(page);
  await capture("6-match-results");
  await page.getByRole("link", { name: /^Apply for/ }).click();
  await expect(page.getByRole("button", { name: "Send application" })).toBeVisible();
  await capture("13-apply");
  await page.getByRole("button", { name: "Send application" }).click();
  await expect(page.getByText("Applied", { exact: true })).toBeVisible();
  await capture("13-applications");
  await startInterview(page, "Mixed", 3);
  await capture("10-interview-question");
  await answerQuestion(page, await technicalAnswer(page));
  await capture("10-interview-technical-feedback");
  await page.getByRole("button", { name: "Next question" }).click();
  await answerQuestion(page, await technicalAnswer(page));
  await page.getByRole("button", { name: "Next question" }).click();
  await answerQuestion(page, "In my last internship our team had to move a reporting page to a new server in one week. " +
    "I was responsible for the database copy. I wrote a script and tested it twice on a copy.");
  await capture("10-interview-behavioural-feedback");
  await page.getByRole("link", { name: "See the report" }).click();
  await capture("11-interview-report");
  await openPage(page, "Interviews");
  await page.getByRole("link", { name: "New interview" }).click();
  await capture("10-interview-start");
  await addJob(page, "Data Analyst", "Contoso", readJob("data_analyst"));
  await compare(page);
  await addJob(page, "Pastry Chef", "Example Bakery", readJob("pastry_chef"));
  await compare(page);
  await capture("6-match-no-score");

  for (const [link, name] of [
    ["Dashboard", "2-dashboard"], ["Resumes", "3-resumes"], ["Jobs", "5-jobs"],
    ["Matches", "8-matches"], ["Interviews", "12-interviews"],
  ]) {
    await openPage(page, link);
    await capture(name);
  }
  await openPage(page, "Matches");
  await page.getByRole("link", { name: "Skill gaps" }).click();
  await capture("7-skill-gaps");
  const boss = await addTechnicalQuestion(
    page.context().browser()!, "Backend Developer", "Databases", "How would you find out why a database query is slow?",
    ["EXPLAIN shows the plan that the database uses.", "A missing index can cause a full table scan.", "Fetching fewer rows and columns makes a query faster."]);
  await capture("15-job-questions", boss);
  await openPage(boss, "Applicants");
  await expect(boss.getByRole("link", { name: "Maya" }).first()).toBeVisible();
  await capture("14-applicants", boss);
  await boss.getByRole("link", { name: "Maya" }).first().click();
  await expect(boss.getByRole("heading", { name: "Fit for the job" })).toBeVisible();
  await capture("14-applicant", boss);
  await chooseInAccountMenu(page, "Profile and settings");
  await capture("9-profile");
  await chooseInAccountMenu(page, "Dark theme");
  await openPage(page, "Dashboard");
  await capture("2-dashboard-dark");
});
