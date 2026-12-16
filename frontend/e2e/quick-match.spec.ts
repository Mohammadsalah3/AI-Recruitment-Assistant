import { expect, test } from "@playwright/test";
import { cvFile, logInAsRecruiter, uniqueId } from "./helpers";

test("quick match ranks a stack of CVs and answers questions about them", async ({ page }) => {
  const id = uniqueId();
  const strong = `Morgan Lee ${id}`;
  const weak = `Riley Chen ${id}`;

  await logInAsRecruiter(page);
  await page.goto("/");
  await page.getByLabel("Job title").fill(`Data Engineer ${id}`);
  await page
    .getByLabel("Job description")
    .fill("We need a data engineer.\nRequired skills: Python, SQL, Airflow\nExperience: 4 years");
  await page.locator('input[type="file"]').setInputFiles([
    cvFile({ name: weak, experience: "1 year", skills: ["Excel"] }),
    cvFile({ name: strong, experience: "5 years", skills: ["Python", "SQL", "Airflow", "dbt"] }),
  ]);
  await expect(page.getByRole("list", { name: "Selected CVs" }).getByRole("listitem")).toHaveCount(2);
  await page.getByRole("button", { name: "Rank candidates" }).click();

  await expect(page).toHaveURL(/\/jobs\/\d+\/applications$/, { timeout: 30_000 });
  const shortlist = page.getByRole("region", { name: /Shortlist/ });
  await expect(page.getByRole("heading", { name: /Shortlist: top 2 of 2/ })).toBeVisible({ timeout: 30_000 });

  // The stronger CV ranks first.
  const names = shortlist.getByRole("heading", { level: 3 });
  await expect(names).toHaveText([strong, weak]);

  await shortlist.getByRole("link", { name: `Ask about ${strong}` }).click();
  await page.getByLabel("Your question").fill("Why is this candidate ranked first?");
  await page.getByRole("button", { name: "Send" }).click();
  await expect(page.getByText("Test AI answer to: Why is this candidate ranked first?")).toBeVisible();
});
