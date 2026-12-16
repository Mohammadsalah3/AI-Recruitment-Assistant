/** Settings shared by the end-to-end tests (override with environment variables). */
export const API_URL = process.env.E2E_API_URL ?? "http://localhost:8000/api/v1";
export const HR_EMAIL = process.env.E2E_HR_EMAIL ?? "e2e-recruiter@example.com";
export const HR_PASSWORD = process.env.E2E_HR_PASSWORD ?? "e2e-recruiter-password";
