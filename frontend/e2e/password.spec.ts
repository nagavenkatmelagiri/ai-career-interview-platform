import { expect, test } from "@playwright/test";
import { clearRateLimits, linkFromEmail, logIn, newAccount, register } from "./helpers";

test.beforeEach(clearRateLimits);

test("a forgotten password is replaced with the link from the email, once", async ({ page, browser }) => {
  test.skip(Boolean(process.env.E2E_SITE), "Another site sends real emails, which this test cannot read.");
  const account = newAccount("farah");
  await register(page, account, "Farah");

  const other = await (await browser.newContext()).newPage();
  await other.goto("/login");
  await other.getByRole("link", { name: "Forgot your password?" }).click();
  await other.getByLabel("Email").fill(account.email);
  await other.getByRole("button", { name: "Send the link" }).click();
  await expect(other.getByText(/an email with a link is on its way/)).toBeVisible();

  const link = await linkFromEmail(account, "reset-password");
  const changed = { ...account, password: `${account.password}-new` };
  await other.goto(link);
  await other.setViewportSize({ width: 375, height: 812 });
  await other.getByLabel("New password", { exact: true }).fill(changed.password);
  await other.getByLabel("Repeat the new password").fill(changed.password);
  expect(await other.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true);
  await other.getByRole("button", { name: "Save the new password" }).click();
  await expect(other.getByText("Your new password is saved.")).toBeVisible();
  await other.getByRole("link", { name: "Log in" }).click();
  await logIn(other, changed);
  await expect(other.getByText(/Confirm your email address/)).toHaveCount(0); // The link came to this address.

  // The login that was still open has ended.
  await page.reload();
  await expect(page.getByText("Your session has ended. Please log in again.")).toBeVisible();

  await page.goto(link);
  await page.getByLabel("New password", { exact: true }).fill("a-third-password-1");
  await page.getByLabel("Repeat the new password").fill("a-third-password-1");
  await page.getByRole("button", { name: "Save the new password" }).click();
  await expect(page.getByRole("link", { name: "Ask for a new link" })).toBeVisible();
});
