// Takes pictures of every page with invented data. Runs only when SCREENSHOT_DIR is set.
import path from "node:path";
import { expect, test } from "@playwright/test";
import { addJob, compare, newAccount, openPage, readJob, register, uploadResume } from "./helpers";

const folder = process.env.SCREENSHOT_DIR;
test.skip(!folder, "Set SCREENSHOT_DIR to take screenshots");
test.use({ deviceScaleFactor: 2 });

const DESKTOP = { width: 1280, height: 800 };
const PHONE = { width: 390, height: 844 };

test("screenshots", async ({ page }) => {
  async function capture(name: string) {
    await expect(page.locator("main [role=status]", { hasText: "Loading" })).toHaveCount(0);
    for (const [size, viewport] of Object.entries({ desktop: DESKTOP, phone: PHONE })) {
      await page.setViewportSize(viewport);
      await page.waitForTimeout(400); // Charts measure their new width.
      await page.screenshot({ path: path.join(folder ?? "", `${name}-${size}.png`), fullPage: true });
    }
    await page.setViewportSize(DESKTOP);
  }

  await page.goto("/login");
  await capture("1-login");
  await page.goto("/register");
  await capture("1-register");
  await register(page, newAccount("maya"), "Maya");
  await capture("2-dashboard-empty");
  await uploadResume(page);
  await capture("4-resume-profile");
  await addJob(page, "Backend Developer", "Northwind", readJob("backend_developer"));
  await capture("5-job-details");
  await compare(page);
  await capture("6-match-results");
  await addJob(page, "Data Analyst", "Contoso", readJob("data_analyst"));
  await compare(page);
  await addJob(page, "Pastry Chef", "Example Bakery", readJob("pastry_chef"));
  await compare(page);
  await capture("6-match-no-score");

  for (const [link, name] of [
    ["Dashboard", "2-dashboard"], ["Resumes", "3-resumes"], ["Jobs", "5-jobs"], ["Skill gaps", "7-skill-gaps"],
    ["Match history", "8-match-history"], ["Profile", "9-profile"],
  ]) {
    await openPage(page, link);
    await capture(name);
  }
});
