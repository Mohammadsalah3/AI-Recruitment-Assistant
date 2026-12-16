import { API_URL, HR_EMAIL, HR_PASSWORD } from "./env";

/** Fail fast, with instructions, if the stack or the seeded recruiter isn't there. */
export default async function globalSetup(): Promise<void> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email: HR_EMAIL, password: HR_PASSWORD }),
    });
  } catch (err) {
    throw new Error(`The API at ${API_URL} isn't reachable. Start the stack first (see e2e/README.md). ${err}`);
  }
  if (!response.ok) {
    throw new Error(
      `Couldn't log in as the E2E recruiter ${HR_EMAIL} (HTTP ${response.status}). Create it with:\n` +
        `  python -m app.scripts.create_hr_user --email ${HR_EMAIL} --full-name "E2E Recruiter" --password <E2E_HR_PASSWORD>`
    );
  }
}
