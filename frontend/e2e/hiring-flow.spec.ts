import { expect, test } from "@playwright/test";
import { cvFile, logIn, logInAsRecruiter, logOut, registerCandidate, uniqueId } from "./helpers";

// One story, in order: a recruiter posts a job, a candidate applies, the recruiter screens and
// shortlists them, and the candidate sees the new status.
test.describe.configure({ mode: "serial" });

const id = uniqueId();
const jobTitle = `Platform Engineer ${id}`;
const candidateName = `Dana Ortiz ${id}`;
const candidate = { email: `dana-${id}@example.com`, password: "candidate-pass-123" };

test("a recruiter creates and publishes a job", async ({ page }) => {
  await logInAsRecruiter(page);
  await page.goto("/jobs/new");
  await page.getByLabel("Job title").fill(jobTitle);
  await page.getByLabel("Description").fill("Build and run the APIs behind our hiring platform.");
  await page.getByLabel("Required skills").fill("Python\nFastAPI\nPostgreSQL");
  await page.getByLabel("Required experience").fill("3 years");
  await page.getByRole("button", { name: "Save as draft" }).click();

  await expect(page.getByRole("heading", { name: jobTitle })).toBeVisible();
  await expect(page.getByText("Draft", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Publish" }).click();
  await expect(page.getByText("Published", { exact: true })).toBeVisible();
});

test("a candidate uploads a CV and applies", async ({ page }) => {
  await registerCandidate(page, candidateName, candidate.email, candidate.password);

  await page.goto("/candidate/profile");
  await page.locator('input[type="file"]').setInputFiles(
    cvFile({ name: candidateName, experience: "6 years", skills: ["Python", "FastAPI", "PostgreSQL", "Docker"] })
  );
  await expect(page.getByText("CV uploaded.")).toBeVisible();
  await expect(page.getByRole("heading", { name: "What we read from your CV", exact: true })).toBeVisible();
  await expect(page.getByText("6 years")).toBeVisible();

  await page.goto("/candidate");
  await page.getByRole("link", { name: new RegExp(jobTitle) }).click();
  await page.getByRole("button", { name: "Apply with my CV" }).click();
  // "Applied" plus the status badge, which also reads "Applied" at this point.
  await expect(page.getByText("Applied", { exact: true }).first()).toBeVisible();
});

test("the recruiter screens applicants and shortlists the candidate", async ({ page }) => {
  await logInAsRecruiter(page);
  await page.goto("/jobs");
  await page.getByRole("link", { name: new RegExp(jobTitle) }).click();
  await page.getByRole("link", { name: "Review applicants" }).click();
  await expect(page.getByRole("heading", { name: "Applicants", exact: true })).toBeVisible();

  await page.getByRole("button", { name: "Run screening" }).click();
  // The background worker processes the run; the page polls until it's done.
  await expect(page.getByRole("heading", { name: /Shortlist: top 1 of 1/ })).toBeVisible({ timeout: 30_000 });

  const shortlist = page.getByRole("region", { name: /Shortlist/ });
  await expect(shortlist.getByRole("heading", { name: candidateName })).toBeVisible();
  // All three required skills matched, so the score bar shows Skills 100.
  await expect(shortlist.getByRole("img", { name: /Overall match \d+ out of 100/ })).toBeVisible();
  await expect(shortlist.getByText("Strongly Recommended")).toBeVisible();

  await shortlist.getByLabel(`Status for ${candidateName}`).selectOption("shortlisted");
  await expect(page.getByLabel(`Status for ${candidateName}`).last()).toHaveValue("shortlisted");
});

test("the candidate sees they were shortlisted", async ({ page }) => {
  await logIn(page, candidate.email, candidate.password);
  await page.goto("/candidate/applications");
  const row = page.getByRole("listitem").filter({ hasText: jobTitle });
  await expect(row.getByText("Shortlisted")).toBeVisible();
  await logOut(page);
});
