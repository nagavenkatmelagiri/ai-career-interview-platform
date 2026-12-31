import { expect, test, type Page } from "@playwright/test";
import { clearRateLimits, newAccount, openAsAdmin, openPage, register } from "./helpers";

test.beforeEach(clearRateLimits);

const PHONE = { width: 375, height: 812 };
const isTooWide = (page: Page) =>
  page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth);

test("a practice test with answers in any order, a reload and a result", async ({ page, browser }) => {
  const asha = newAccount("practice");
  await register(page, asha, "Asha");
  await openPage(page, "Practice tests");
  const started = page.waitForResponse((response) => response.url().endsWith("/practice-tests/") && response.request().method() === "POST");
  await page.getByRole("button", { name: "Start database test" }).click();
  expect((await (await started).json()).questions[0].correct).toBeNull();

  const choices = page.getByRole("radio");
  await expect(page.getByRole("heading", { name: "Question 1 of 10" })).toBeVisible();
  await choices.nth(2).check();
  await page.getByRole("button", { name: "Next" }).click();
  await choices.nth(0).check();
  await page.getByRole("button", { name: "Question 10, empty" }).click();
  await choices.nth(1).check();
  await page.reload();
  await expect(page.getByRole("heading", { name: "Question 3 of 10" })).toBeVisible(); // The first empty one.
  await expect(page.getByText("3 of 10 answered")).toBeVisible();
  await page.getByRole("button", { name: "Previous" }).click();
  await expect(choices.nth(0)).toBeChecked();
  await page.keyboard.press("Tab"); // From the question to its options.
  await page.keyboard.press("ArrowDown");
  await expect(choices.nth(1)).toBeChecked();

  await page.setViewportSize(PHONE);
  for (let number = 1; number <= 10; number += 1) {
    await page.getByRole("button", { name: new RegExp(`^Question ${number},`) }).click();
    expect(await isTooWide(page), `Question ${number} is too wide for a phone`).toBe(false);
  }
  await page.getByRole("button", { name: "Submit test" }).click();
  await expect(page.getByText(/^7 questions without an answer/)).toBeVisible();
  await page.getByRole("button", { name: "Submit anyway" }).click();
  await expect(page.getByRole("heading", { name: /^You got \d+ of 10 right$/ })).toBeVisible();
  await expect(page.getByText("Not answered")).toHaveCount(7);
  await expect(page.getByText(/^(Correct answer|Your answer, correct)$/)).toHaveCount(10);
  expect(await isTooWide(page)).toBe(false);
  const resultUrl = page.url();

  await page.getByRole("link", { name: "Take another test" }).click();
  await expect(page.getByRole("link", { name: "Database test" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Start database test" })).toBeVisible();
  expect(await isTooWide(page)).toBe(false);

  // Somebody else, even an administrator, cannot open it. This test adds no questions, because they would stay.
  const boss = await openAsAdmin(browser);
  await boss.goto(resultUrl);
  await expect(boss.getByRole("alert")).toBeVisible();
  await boss.goto("/admin/questions");
  await boss.setViewportSize(PHONE);
  await expect(boss.getByRole("heading", { name: "All questions" })).toBeVisible();
  await expect(boss.getByRole("listitem").first()).toBeVisible();
  expect(await isTooWide(boss)).toBe(false);
  await boss.context().close();
});
