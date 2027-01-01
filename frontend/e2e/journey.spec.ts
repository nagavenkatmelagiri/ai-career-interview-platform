import { expect, test, type Page } from "@playwright/test";
import { addJob, chooseInAccountMenu, clearRateLimits, logIn, newAccount, openAsAdmin, openPage, readJob, register, uploadResume } from "./helpers";

test.beforeEach(clearRateLimits);

const PHONE_PAGES = ["Home", "Resumes", "Jobs", "Applications", "Matches", "Interviews", "Practice tests", "Profile and settings"];

/** Collect problems that a person would not notice on the screen. */
function watchConsole(page: Page): string[] {
  const problems: string[] = [];
  page.on("pageerror", (error) => problems.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") problems.push(message.text());
  });
  return problems;
}

const isTooWide = (page: Page) =>
  page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth);

test("from registration to a match report, and nobody else can see it", async ({ page, browser }) => {
  const problems = watchConsole(page);
  const asha = newAccount("asha");
  await register(page, asha, "Asha");
  await uploadResume(page);

  const text = readJob("backend_developer");
  await addJob(page, "Backend Developer", "Northwind", text);
  expect(await page.getByText(text.trim().split("\n")[0]).last().innerText()).toContain("\n"); // Line breaks are kept.

  // The resume page suggests the new job, with the score that the full report then shows.
  await openPage(page, "Resumes");
  await page.getByRole("link", { name: "single_column.pdf" }).click();
  const all = page.getByRole("button", { name: /^Show all/ });
  await expect(page.getByText(/open jobs? asks? for skills in your resume/)).toBeVisible();
  if (await all.isVisible()) await all.click();
  const suggestion = page.getByRole("listitem").filter({ hasText: "Northwind" }).first();
  await expect(suggestion).toContainText("73 out of 100");
  await page.setViewportSize({ width: 375, height: 812 });
  expect(await isTooWide(page)).toBe(false);
  await page.setViewportSize({ width: 1280, height: 800 });
  await suggestion.getByRole("button", { name: "See the full match for Backend Developer" }).click();
  await expect(page.getByRole("heading", { name: "Match report" })).toBeVisible();
  await expect(page.getByText("72.67").first()).toBeVisible();
  await expect(page.locator("main mark").first()).toBeVisible();
  const reportUrl = page.url();

  // A reload uses the refresh token, which is the only one stored.
  await page.reload();
  await expect(page.getByRole("heading", { name: "Match report" })).toBeVisible();
  const stored = await page.evaluate(() => [Object.keys(localStorage), Object.keys(sessionStorage)]);
  expect(stored).toEqual([[], ["refresh_token"]]);

  await openPage(page, "Matches");
  await page.getByRole("link", { name: "Skill gaps" }).click();
  await expect(page.getByText(/^Based on 1 job/)).toBeVisible();
  await openPage(page, "Matches");
  await expect(page.getByRole("link", { name: "Backend Developer, Northwind" })).toBeVisible();

  // Phone size: nothing may be wider than the screen.
  await page.setViewportSize({ width: 375, height: 812 });
  for (const name of PHONE_PAGES) {
    await openPage(page, name);
    await expect(page.locator("main [role=status]", { hasText: "Loading" })).toHaveCount(0);
    expect(await isTooWide(page), `${name} is too wide for a phone`).toBe(false);
  }
  await openPage(page, "Matches");
  await page.getByRole("link", { name: "Skill gaps" }).click();
  await expect(page.getByText(/^Based on 1 job/)).toBeVisible();
  expect(await isTooWide(page), "Skill gaps is too wide for a phone").toBe(false);
  await page.setViewportSize({ width: 1024, height: 768 }); // The narrowest size with the full menu.
  expect(await isTooWide(page)).toBe(false);
  await page.setViewportSize({ width: 1280, height: 800 });
  await chooseInAccountMenu(page, "Dark theme");
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark"); // Also proves that theme.js may run.
  const copiedLogin = await page.evaluate(() => sessionStorage.getItem("refresh_token"));
  const renew = () => page.request.post("/api/v1/auth/token/refresh", { data: { refresh: copiedLogin } });
  expect((await renew()).status()).toBe(200);
  const cancelled = page.waitForResponse("**/api/v1/auth/logout");
  await chooseInAccountMenu(page, "Log out");
  await expect(page.getByRole("heading", { name: "Log in" })).toBeVisible();
  expect((await cancelled).status()).toBe(204);
  expect((await renew()).status()).toBe(401); // A copy of the login is useless now.
  expect(await page.evaluate(() => sessionStorage.length)).toBe(0);
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  for (const width of [1024, 768, 375]) {
    await page.setViewportSize({ width, height: 800 });
    expect(await isTooWide(page), `The first page is too wide at ${width}`).toBe(false);
  }
  await page.getByRole("navigation", { name: "Footer" }).getByRole("link", { name: "Privacy" }).click();
  await expect(page.getByRole("heading", { name: "Privacy", level: 1 })).toBeInViewport();
  expect(await isTooWide(page), "The privacy page is too wide for a phone").toBe(false);
  await page.getByRole("link", { name: "Terms of use" }).click();
  await expect(page.getByRole("heading", { name: "Terms of use", level: 1 })).toBeInViewport();
  expect(await isTooWide(page), "The terms are too wide for a phone").toBe(false);
  await page.setViewportSize({ width: 1280, height: 800 });
  expect(problems).toEqual([]);

  // The second person uses the same tab, so leftovers would show.
  clearRateLimits(); // Reloads and renewals above count as logins.
  const ben = newAccount("ben");
  await register(page, ben, "Ben");
  await expect(page.getByText("No matches yet")).toBeVisible();
  await expect(page.getByText("No resumes yet")).toBeVisible();
  await openPage(page, "Jobs"); // The job is shared, but not what Asha did with it.
  await expect(page.getByRole("link", { name: "Backend Developer" }).first()).toBeVisible();
  await page.goto(reportUrl);
  await expect(page.getByRole("alert")).toContainText(/not|no /i);
  await expect(page.getByText("72.67")).toHaveCount(0);

  // Asha can still read the report, from another browser.
  const other = await (await browser.newContext()).newPage();
  await other.goto(reportUrl);
  await logIn(other, asha);
  await other.goto(reportUrl);
  await expect(other.getByRole("heading", { name: "Match report" })).toBeVisible();
  await expect(other.getByText("72.67").first()).toBeVisible();
});

test("a password change ends other sessions, only an administrator manages jobs, and deleting is permanent", async ({ page, browser }) => {
  const account = newAccount("chitra");
  await register(page, account, "Chitra");
  await addJob(page, "Pastry Chef", "Example Bakery", readJob("pastry_chef"));
  const jobUrl = page.url();

  const other = await (await browser.newContext()).newPage();
  await other.goto("/login");
  await logIn(other, account);

  await chooseInAccountMenu(page, "Profile and settings");
  const newPassword = `${account.password}-new`;
  await page.getByLabel("Current password").fill(account.password);
  await page.getByLabel("New password", { exact: true }).fill(newPassword);
  await page.getByLabel("Repeat the new password").fill(newPassword);
  await page.getByRole("button", { name: "Change password" }).click();
  await expect(page.getByText(/Your password is changed/)).toBeVisible();

  await chooseInAccountMenu(other, "Profile and settings");
  await openPage(other, "Resumes");
  await expect(other.getByText("Your session has ended. Please log in again.")).toBeVisible();

  await expect(page.getByRole("link", { name: "Manage jobs" })).toHaveCount(0);
  await page.goto("/admin/jobs");
  await expect(page.getByRole("heading", { name: "Page not found" })).toBeVisible();

  const boss = await openAsAdmin(browser);
  await openPage(boss, "Manage jobs");
  await boss.getByRole("link", { name: "Pastry Chef" }).first().click();
  await boss.getByRole("button", { name: "Close job" }).click();
  await expect(boss.getByText("Job closed")).toBeVisible();
  await page.goto(jobUrl); // Chitra never used it, so for her it is gone.
  await expect(page.getByRole("alert")).toContainText(/not|no /i);

  await boss.getByRole("button", { name: "Delete", exact: true }).focus();
  await boss.keyboard.press("Enter");
  await expect(boss.getByRole("dialog")).toContainText("erased permanently");
  await boss.keyboard.press("Escape");
  await expect(boss.locator("dialog")).toHaveCount(0); // Removed, not only closed.
  await expect(boss.getByRole("button", { name: "Delete", exact: true })).toBeFocused();
  await boss.setViewportSize({ width: 375, height: 812 });
  expect(await isTooWide(boss)).toBe(false);
  await openPage(boss, "Manage jobs");
  expect(await isTooWide(boss)).toBe(false);
  await boss.getByRole("link", { name: "Pastry Chef" }).first().click();
  await boss.getByRole("button", { name: "Delete", exact: true }).click();
  await boss.getByRole("button", { name: "Delete job" }).click();
  await expect(boss.getByText("Job deleted")).toBeVisible();

  await chooseInAccountMenu(page, "Profile and settings");
  await page.getByRole("button", { name: "Delete account" }).click();
  await page.getByLabel("Your password").fill(account.password); // The old one.
  await page.getByRole("button", { name: "Delete everything" }).click();
  await expect(page.getByText("The password is incorrect.")).toBeVisible();
  await page.getByLabel("Your password").fill(newPassword);
  await page.getByRole("button", { name: "Delete everything" }).click();
  await expect(page.getByRole("heading", { name: "Log in" })).toBeVisible();
  await page.getByLabel("Email").fill(account.email);
  await page.getByLabel("Password").fill(newPassword);
  await page.getByRole("button", { name: "Log in" }).click();
  await expect(page.getByRole("alert")).toContainText("The email or password is incorrect."); // Not the message about too many logins.
});
