import { randomBytes } from "node:crypto";
import { readFileSync } from "node:fs";
import path from "node:path";
import { expect, type Page } from "@playwright/test";
import { BACKEND } from "./backend";

const fixtures = path.join(BACKEND, "tests/fixtures"); // Invented resumes and jobs.
export const RESUME = path.join(fixtures, "resumes/single_column.pdf");
export const readJob = (name: string) => readFileSync(path.join(fixtures, `jobs/${name}.txt`), "utf-8").replaceAll("\r\n", "\n");

export interface Account {
  email: string;
  password: string;
}

/** A new account for each run. cleanup.py recognises these addresses. */
export function newAccount(name: string): Account {
  return { email: `browser-test-${Date.now()}-${name}@example.com`, password: randomBytes(12).toString("hex") };
}

export async function openPage(page: Page, name: string) {
  await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name, exact: true }).click();
}

export async function register(page: Page, account: Account, firstName: string) {
  await page.goto("/register");
  await page.getByLabel("First name").fill(firstName);
  await page.getByLabel("Email").fill(account.email);
  await page.getByLabel("Password").fill(account.password);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByText(`Welcome back, ${firstName}.`)).toBeVisible();
}

export async function logIn(page: Page, account: Account) {
  await page.getByLabel("Email").fill(account.email);
  await page.getByLabel("Password").fill(account.password);
  await page.getByRole("button", { name: "Log in" }).click();
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();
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

/** From a job's page, compare it with the newest resume. */
export async function compare(page: Page) {
  await page.getByRole("button", { name: "Compare" }).click();
  await expect(page.getByRole("heading", { name: "Match report" })).toBeVisible();
}
