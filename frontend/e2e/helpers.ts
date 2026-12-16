import { expect, type Page } from "@playwright/test";
import { HR_EMAIL, HR_PASSWORD } from "./env";

/** A short id that keeps every run's accounts and jobs distinct. */
export function uniqueId(): string {
  return `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;
}

function escapePdfText(text: string): string {
  return text.replace(/\\/g, "\\\\").replace(/\(/g, "\\(").replace(/\)/g, "\\)");
}

/**
 * Build a minimal, valid one-page PDF with one text line per entry. The test AI provider reads
 * "Key: value" lines, so these lines decide what gets extracted from a CV.
 */
export function makePdf(lines: string[]): Buffer {
  const stream = [
    "BT /F1 11 Tf 50 780 Td 14 TL",
    ...lines.map((line, i) => `${i === 0 ? "" : "T* "}(${escapePdfText(line)}) Tj`),
    "ET",
  ].join("\n");
  const objects = [
    "<< /Type /Catalog /Pages 2 0 R >>",
    "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
    "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
    `<< /Length ${Buffer.byteLength(stream)} >>\nstream\n${stream}\nendstream`,
    "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
  ];
  let pdf = "%PDF-1.4\n";
  const offsets: number[] = [];
  objects.forEach((body, i) => {
    offsets.push(Buffer.byteLength(pdf));
    pdf += `${i + 1} 0 obj\n${body}\nendobj\n`;
  });
  const xrefOffset = Buffer.byteLength(pdf);
  pdf += `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n`;
  pdf += offsets.map((o) => `${String(o).padStart(10, "0")} 00000 n \n`).join("");
  pdf += `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xrefOffset}\n%%EOF\n`;
  return Buffer.from(pdf, "latin1");
}

export interface CvSpec {
  name: string;
  title?: string;
  experience: string;
  skills: string[];
}

export function cvFile(cv: CvSpec) {
  return {
    name: `${cv.name.replace(/\s+/g, "_")}_CV.pdf`,
    mimeType: "application/pdf",
    buffer: makePdf([
      `Name: ${cv.name}`,
      `Title: ${cv.title ?? "Software Engineer"}`,
      `Experience: ${cv.experience}`,
      `Skills: ${cv.skills.join(", ")}`,
    ]),
  };
}

export async function logIn(page: Page, email: string, password: string): Promise<void> {
  await page.goto("/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Log in" }).click();
  await expect(page.getByRole("button", { name: "Log out" })).toBeVisible();
}

export async function logInAsRecruiter(page: Page): Promise<void> {
  await logIn(page, HR_EMAIL, HR_PASSWORD);
}

export async function logOut(page: Page): Promise<void> {
  await page.getByRole("button", { name: "Log out" }).click();
  await expect(page).toHaveURL(/\/login$/);
}

/** Register a new candidate through the UI; they land signed in on the job board. */
export async function registerCandidate(page: Page, name: string, email: string, password = "candidate-pass-123") {
  await page.goto("/register");
  await page.getByLabel("Full name").fill(name);
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("heading", { name: "Open roles", exact: true })).toBeVisible();
  return { email, password };
}
