import { execFileSync } from "node:child_process";
import { randomBytes } from "node:crypto";
import { readFileSync } from "node:fs";
import path from "node:path";
import { expect, type Page } from "@playwright/test";
import { BACKEND, backendEnv, PYTHON } from "./backend";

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
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("heading", { name: `Welcome back, ${firstName}` })).toBeVisible();
}

export async function logIn(page: Page, account: Account) {
  await page.getByLabel("Email").fill(account.email);
  await page.getByLabel("Password").fill(account.password);
  await page.getByRole("button", { name: "Log in" }).click();
  await expect(page.getByRole("heading", { name: /^Welcome back/ })).toBeVisible();
}

export async function uploadResume(page: Page) {
  await openPage(page, "Resumes");
  const chooser = page.waitForEvent("filechooser");
  await page.getByRole("button", { name: "Choose a file" }).click();
  await (await chooser).setFiles(RESUME);
  await expect(page.getByRole("heading", { name: "single_column.pdf" })).toBeVisible();
  await expect(page.getByRole("heading", { name: /^Skills found/ })).toBeVisible({ timeout: 120_000 });
}

export async function addJob(page: Page, title: string, company: string, text: string) {
  await openPage(page, "Jobs");
  await page.getByLabel("Job title").fill(title);
  await page.getByLabel("Company").fill(company);
  await page.getByLabel("Job description").fill(text);
  await page.getByRole("button", { name: "Add job" }).click();
  await expect(page.getByRole("heading", { name: title, level: 1 })).toBeVisible();
  await expect(page.getByRole("heading", { name: "What this job asks for" })).toBeVisible({ timeout: 60_000 });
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
