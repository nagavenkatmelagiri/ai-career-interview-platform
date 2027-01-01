import { expect, test } from "@playwright/test";
import { addJob, clearRateLimits, linkFromEmail, newAccount, openAsAdmin, openPage, readJob, register, uploadResume } from "./helpers";

test.beforeEach(clearRateLimits);

test("a person applies, the administrator reads the resume and decides, and withdrawing ends the access", async ({ page, browser }) => {
  test.skip(Boolean(process.env.E2E_SITE), "Another site sends real emails, which this test cannot read.");
  const title = `Backend Developer ${Date.now()}`; // The database is shared, so the name must be unique.
  const dev = newAccount("dev");
  await register(page, dev, "Dev");
  await uploadResume(page);
  await addJob(page, title, "Northwind", readJob("backend_developer"));

  await page.getByRole("link", { name: `Apply for ${title}` }).click();
  await expect(page.getByText(/Confirm your email address before you apply/)).toBeVisible();
  const applyUrl = page.url();
  await page.goto(await linkFromEmail(dev, "confirm-email"));
  await page.getByRole("button", { name: "Confirm my address" }).click();
  await expect(page.getByText("Your email address is confirmed.")).toBeVisible();
  await page.goto(applyUrl);
  await expect(page.getByText(/administrators of this website can see/)).toBeVisible();
  await page.setViewportSize({ width: 375, height: 812 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true);
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.getByRole("button", { name: "Send application" }).click();
  const mine = page.getByRole("listitem").filter({ hasText: title });
  await expect(mine).toContainText("Applied");

  const boss = await openAsAdmin(browser);
  await openPage(boss, "Applicants");
  await boss.getByLabel("Job", { exact: true }).selectOption({ label: `${title}, Northwind` });
  await expect(boss.getByText("Best match first.")).toBeVisible();
  const row = boss.getByRole("listitem").filter({ hasText: dev.email });
  await expect(row).toContainText("Match: 72.67 / 100");
  await expect(row).toContainText("Practice interview: none yet");
  await row.getByRole("link", { name: "Dev" }).click();
  await expect(boss.getByRole("heading", { name: "Movie Recommendation System" })).toBeVisible();
  await boss.getByRole("button", { name: "Shortlist" }).click();
  await expect(boss.getByText("Applicant shortlisted")).toBeVisible();
  for (const width of [1024, 375]) {
    await boss.setViewportSize({ width, height: 800 });
    expect(await boss.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true);
  }

  await page.reload();
  await expect(mine).toContainText("Shortlisted");
  await mine.getByRole("button", { name: `Withdraw from ${title}` }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Withdraw" }).click();
  await expect(page.getByText("No applications yet")).toBeVisible();
  await boss.reload();
  await expect(boss.getByRole("alert")).toContainText(/not found|no /i);
});
