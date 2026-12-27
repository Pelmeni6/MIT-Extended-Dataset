import { expect, test } from "@playwright/test";

test("home page shows branding, disclaimer and planned directions", async ({ page }) => {
  await page.goto("/");

  await expect(page.getByRole("heading", { level: 1, name: "MIT EXTENDED DATASET" })).toBeVisible();
  await expect(page.getByText("MIT ADMISSIONS RESEARCH PLATFORM").first()).toBeVisible();
  await expect(
    page.getByText("Independent research project. Not affiliated with MIT.").first(),
  ).toBeVisible();
  await expect(page.getByRole("heading", { name: "Admissions Research" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Applicant Profiles" })).toBeVisible();
});
