import { execFileSync } from "node:child_process";
import { randomBytes } from "node:crypto";
import { existsSync, readdirSync, readFileSync } from "node:fs";
import path from "node:path";
import { expect, type Browser, type Page } from "@playwright/test";
import { BACKEND, backendEnv, EMAILS, PYTHON } from "./backend";

const fixtures = path.join(BACKEND, "tests/fixtures"); // Invented resumes and jobs.
export const RESUME = path.join(fixtures, "resumes/single_column.pdf");
export const readJob = (name: string) => readFileSync(path.join(fixtures, `jobs/${name}.txt`), "utf-8").replaceAll("\r\n", "\n");

export interface Account {
  email: string;
  password: string;
}

/**
 * Forget earlier logins. The tests log in more often than the 10 times a minute that one address may.
 * This touches only the rate limit counters in the Redis database that belongs to these tests.
 * With E2E_SITE the limits stay as they are, so run one test at a time, more than a minute apart.
 */
export function clearRateLimits() {
  if (process.env.E2E_SITE) return;
  const script = "import redis, sys; r = redis.Redis.from_url(sys.argv[1]); [r.delete(k) for k in r.scan_iter('careerai:*throttle_*')]";
  execFileSync(PYTHON, ["-c", script, backendEnv.REDIS_URL]);
}

/** A new account for each run. cleanup.py recognises these addresses. */
export function newAccount(name: string): Account {
  return { email: `browser-test-${Date.now()}-${name}@example.com`, password: randomBytes(12).toString("hex") };
}

export async function openPage(page: Page, name: string) {
  const menu = page.getByRole("navigation", { name: "Main" });
  const link = menu.getByRole("link", { name, exact: true });
  await menu.getByRole("link").first().waitFor(); // The menu appears once the kind of account is known.
  if (!(await link.isVisible())) await menu.getByRole("button", { name: "More" }).click(); // On a phone.
  await link.click();
}

export async function chooseInAccountMenu(page: Page, name: string) {
  await page.getByRole("button", { name: /Account and settings/ }).click();
  await page.getByText(name, { exact: true }).click();
}

export async function register(page: Page, account: Account, firstName: string) {
  await page.goto("/register");
  await page.getByLabel("First name").fill(firstName);
  await page.getByLabel("Email").fill(account.email);
  await page.getByLabel("Password").fill(account.password);
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("heading", { name: `Welcome back, ${firstName}` })).toBeVisible();
}

export async function logIn(page: Page, account: Account) {
  await page.getByLabel("Email").fill(account.email);
  await page.getByLabel("Password").fill(account.password);
  await page.getByRole("button", { name: "Log in" }).click();
  await expect(page.getByRole("heading", { name: /^(Welcome back|Manage jobs$)/ })).toBeVisible();
}

/** Wait for an email to this person and return the link in it. Only for the tests' own server, which saves emails as files. */
export async function linkFromEmail(account: Account, page: "confirm-email" | "reset-password"): Promise<string> {
  const find = () => {
    const emails = existsSync(EMAILS) ? readdirSync(EMAILS).map((name) => readFileSync(path.join(EMAILS, name), "utf-8")) : [];
    const email = emails.find((text) => text.includes(`To: ${account.email}`) && text.includes(`/${page}#`));
    return email?.match(/^http:\S+$/m)?.[0] ?? "";
  };
  await expect.poll(find, { timeout: 60_000 }).not.toBe("");
  return find();
}

export async function uploadResume(page: Page) {
  await openPage(page, "Resumes");
  const chooser = page.waitForEvent("filechooser");
  await page.getByRole("button", { name: "Choose a file" }).click();
  await (await chooser).setFiles(RESUME);
  await expect(page.getByRole("heading", { name: "single_column.pdf" })).toBeVisible();
  await expect(page.getByRole("heading", { name: /^Skills found/ })).toBeVisible({ timeout: 120_000 });
}

let admin: Account | undefined;

/** A page logged in as an administrator, who alone can add jobs. The account is made once for each run. */
export async function openAsAdmin(browser: Browser): Promise<Page> {
  if (!admin) {
    const { E2E_SITE, E2E_ADMIN_EMAIL: email, E2E_ADMIN_PASSWORD: password } = process.env;
    if (E2E_SITE) {
      if (!email || !password) throw new Error("With E2E_SITE, also set E2E_ADMIN_EMAIL and E2E_ADMIN_PASSWORD.");
      admin = { email, password };
    } else {
      admin = newAccount("admin");
      execFileSync(
        PYTHON, [path.join(BACKEND, "manage.py"), "createsuperuser", "--noinput", "--username", admin.email, "--email", admin.email],
        { cwd: BACKEND, env: { ...process.env, ...backendEnv, DJANGO_SUPERUSER_PASSWORD: admin.password } });
    }
  }
  const page = await (await browser.newContext()).newPage();
  await page.goto("/login");
  await logIn(page, admin);
  return page;
}

/** An administrator adds a job, then the person on `page` opens it. */
export async function addJob(page: Page, title: string, company: string, text: string) {
  const boss = await openAsAdmin(page.context().browser()!);
  await openPage(boss, "Manage jobs");
  await boss.getByLabel("Job title").fill(title);
  await boss.getByLabel("Company").fill(company);
  await boss.getByLabel("Job description").fill(text);
  await boss.getByRole("button", { name: "Add job" }).click();
  await expect(boss.getByRole("heading", { name: title, level: 1 })).toBeVisible();
  await expect(boss.getByRole("heading", { name: "What this job asks for" })).toBeVisible({ timeout: 60_000 });
  await boss.context().close();

  await page.reload(); // The list may be a few seconds old.
  await openPage(page, "Jobs");
  await page.getByRole("link", { name: title }).first().click(); // The newest is first.
  await expect(page.getByRole("heading", { name: "What this job asks for" })).toBeVisible();
}

/** An administrator adds an interview question to the newest job with this title. */
export async function addTechnicalQuestion(browser: Browser, jobTitle: string, topic: string, text: string, points: string[]): Promise<Page> {
  const boss = await openAsAdmin(browser);
  await boss.getByRole("link", { name: jobTitle }).first().click();
  await boss.getByRole("button", { name: "Add a question" }).click();
  await boss.getByLabel("Topic").fill(topic);
  await boss.getByLabel("Question", { exact: true }).fill(text);
  await boss.getByLabel("What a good answer says").fill(points.join("\n"));
  await boss.getByRole("button", { name: "Add question", exact: true }).click();
  await expect(boss.getByRole("heading", { name: text })).toBeVisible();
  return boss;
}

/** Start an interview for the newest resume and job, and wait for the model to write the questions. */
export async function startInterview(page: Page, type: "Mixed" | "Technical" | "Behavioural", count: number) {
  await openPage(page, "Interviews");
  await page.getByRole("link", { name: "New interview" }).first().click();
  await page.getByRole("radio", { name: new RegExp(`^${type}`) }).check();
  await page.getByLabel("Number of questions").selectOption(String(count));
  await page.getByRole("button", { name: "Start interview" }).click();
  await expect(page.getByText(`Question 1 of ${count}`, { exact: true })).toBeVisible({ timeout: 120_000 });
}

/** Send an answer and wait until the model has checked it. */
export async function answerQuestion(page: Page, text: string) {
  await page.getByLabel("Your answer").fill(text);
  await page.getByRole("button", { name: "Send answer" }).click();
  await expect(page.getByRole("heading", { name: /^You covered|^Parts of your story/ })).toBeVisible({ timeout: 90_000 });
}

/** From a job's page, compare it with the newest resume. */
export async function compare(page: Page) {
  await page.getByRole("button", { name: "Compare", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Match report" })).toBeVisible();
}
