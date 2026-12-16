import { expect, test } from "@playwright/test";
import { API_URL } from "./env";
import { logIn, logOut, registerCandidate, uniqueId } from "./helpers";

test("a signed-out visitor is sent to log in, with no 'session expired' notice", async ({ page }) => {
  await page.goto("/jobs");
  await expect(page).toHaveURL(/\/login$/);
  await expect(page.getByRole("heading", { name: "Log in", exact: true })).toBeVisible();
  await expect(page.getByText("Your session expired")).toHaveCount(0);
});

test("a candidate can register, log out and log back in", async ({ page }) => {
  const id = uniqueId();
  const { email, password } = await registerCandidate(page, `Avery ${id}`, `avery-${id}@example.com`);

  await logOut(page);
  await page.goto("/candidate");
  await expect(page).toHaveURL(/\/login$/);

  await logIn(page, email, password);
  await expect(page.getByRole("heading", { name: "Open roles", exact: true })).toBeVisible();
});

test("the session token never reaches page scripts", async ({ page, context }) => {
  const id = uniqueId();
  await registerCandidate(page, `Blake ${id}`, `blake-${id}@example.com`);

  const cookies = await context.cookies();
  const session = cookies.filter((c) => c.name === "ra_access" || c.name === "ra_refresh");
  expect(session.map((c) => c.name).sort()).toEqual(["ra_access", "ra_refresh"]);
  expect(session.every((c) => c.httpOnly)).toBe(true);

  const fromScript = await page.evaluate(() => ({ cookie: document.cookie, stored: localStorage.getItem("auth_token") }));
  expect(fromScript.cookie).not.toContain("ra_");
  expect(fromScript.stored).toBeNull();
});

test("an expired access cookie is renewed silently", async ({ page, context }) => {
  const id = uniqueId();
  await registerCandidate(page, `Casey ${id}`, `casey-${id}@example.com`);

  // Simulate the 15-minute access token running out; the refresh cookie is still valid.
  await context.clearCookies({ name: "ra_access" });

  const refresh = page.waitForResponse((r) => r.url().endsWith("/auth/refresh") && r.request().method() === "POST");
  await page.goto("/candidate/applications");
  expect((await refresh).status()).toBe(200);
  await expect(page.getByRole("heading", { name: "My applications", exact: true })).toBeVisible();
  await expect(page).toHaveURL(/\/candidate\/applications$/);
});

test("logging out ends the session on the server", async ({ page, context }) => {
  const id = uniqueId();
  await registerCandidate(page, `Drew ${id}`, `drew-${id}@example.com`);
  const refreshCookie = (await context.cookies()).find((c) => c.name === "ra_refresh");
  expect(refreshCookie).toBeDefined();

  await logOut(page);

  // Replaying the old refresh token must not work after logout.
  await context.addCookies([refreshCookie!]);
  const replay = await page.request.post(`${API_URL}/auth/refresh`, { headers: { "X-CSRF-Protection": "1" } });
  expect(replay.status()).toBe(401);
});
