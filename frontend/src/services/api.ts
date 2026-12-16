import type { Application, ApplicationForHR, ApplicationStatus } from "@/types/application";
import type { LoginRequest, RegisterRequest, TokenResponse, User } from "@/types/auth";
import type { ChatRequest, ChatResponse } from "@/types/chat";
import type { CandidateProfile, CandidateUploadResponse } from "@/types/candidate";
import type {
  GeneratedJobPosting,
  Job,
  JobCreateRequest,
  JobCreateResponse,
  JobGenerateRequest,
  JobUpdateRequest,
} from "@/types/job";
import type { RunScreeningRequest, ScreeningResult, ScreeningRun, ScreeningRunSummary } from "@/types/screening";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";
// Sessions live in httpOnly cookies set by the API, out of reach of page scripts. Every request
// sends them (credentials: "include") plus this header, which the API requires on cookie-authenticated
// writes as CSRF protection.
const CSRF_HEADERS = { "X-CSRF-Protection": "1" };

// Called when the session can't be renewed (logged out elsewhere, expired, or revoked).
let unauthorizedHandler: (() => void) | null = null;

export function setUnauthorizedHandler(handler: (() => void) | null): void {
  unauthorizedHandler = handler;
}

// Paths where a 401 means "wrong credentials" or "no session", never "try refreshing".
const NO_REFRESH_PATHS = new Set(["/auth/login", "/auth/register", "/auth/refresh", "/auth/logout"]);

let refreshInFlight: Promise<boolean> | null = null;

/** Renew the access cookie. Concurrent callers share one request, since each refresh rotates the token. */
function refreshSession(): Promise<boolean> {
  refreshInFlight ??= fetch(`${API_BASE_URL}/auth/refresh`, {
    method: "POST",
    credentials: "include",
    headers: CSRF_HEADERS,
  })
    .then((response) => response.ok)
    .catch(() => false)
    .finally(() => {
      refreshInFlight = null;
    });
  return refreshInFlight;
}

/** fetch with session cookies; on a 401, refresh the session once and retry. */
async function authFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const send = () =>
    fetch(`${API_BASE_URL}${path}`, {
      ...init,
      credentials: "include",
      headers: { ...CSRF_HEADERS, ...init.headers },
    });

  const response = await send();
  if (response.status !== 401 || NO_REFRESH_PATHS.has(path)) return response;

  if (await refreshSession()) {
    const retried = await send();
    if (retried.status !== 401) return retried;
  }
  unauthorizedHandler?.();
  return response;
}

/** Remove the token older versions kept in localStorage (it was readable by any script on the page). */
export function clearLegacyStoredToken(): void {
  if (typeof window !== "undefined") window.localStorage.removeItem("auth_token");
}

/** Turn anything thrown into a message fit to show the user. */
export function errorMessage(err: unknown, fallback = "Something went wrong. Please try again."): string {
  if (err instanceof Error && err.message) return err.message;
  return fallback;
}

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

interface ValidationDetail {
  msg?: string;
}

async function extractErrorMessage(response: Response): Promise<string> {
  try {
    const data = await response.json();
    if (typeof data.detail === "string") {
      return data.detail;
    }
    if (Array.isArray(data.detail)) {
      const messages = (data.detail as ValidationDetail[]).map((item) => item.msg).filter(Boolean);
      if (messages.length > 0) return messages.join("; ");
    }
  } catch {
    // response body wasn't JSON; fall through to the default message
  }
  return `Request failed with status ${response.status}`;
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const isFormData = options.body instanceof FormData;
  const response = await authFetch(path, {
    ...options,
    headers: {
      ...(isFormData ? {} : { "Content-Type": "application/json" }),
      ...options.headers,
    },
  });

  if (!response.ok) {
    throw new ApiError(response.status, await extractErrorMessage(response));
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export async function registerUser(payload: RegisterRequest): Promise<User> {
  return request<User>("/auth/register", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function loginUser(payload: LoginRequest): Promise<TokenResponse> {
  return request<TokenResponse>("/auth/login", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function getCurrentUser(): Promise<User> {
  return request<User>("/auth/me");
}

export async function logoutUser(): Promise<void> {
  await request<void>("/auth/logout", { method: "POST" });
}

export async function createJob(payload: JobCreateRequest): Promise<JobCreateResponse> {
  return request<JobCreateResponse>("/jobs", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function listJobs(): Promise<Job[]> {
  return request<Job[]>("/jobs");
}

export async function getJob(jobId: number): Promise<Job> {
  return request<Job>(`/jobs/${jobId}`);
}

export async function updateJob(jobId: number, payload: JobUpdateRequest): Promise<Job> {
  return request<Job>(`/jobs/${jobId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function deleteJob(jobId: number): Promise<void> {
  await request<void>(`/jobs/${jobId}`, { method: "DELETE" });
}

export async function publishJob(jobId: number): Promise<Job> {
  return request<Job>(`/jobs/${jobId}/publish`, { method: "POST" });
}

export async function unpublishJob(jobId: number): Promise<Job> {
  return request<Job>(`/jobs/${jobId}/unpublish`, { method: "POST" });
}

export async function closeJob(jobId: number): Promise<Job> {
  return request<Job>(`/jobs/${jobId}/close`, { method: "POST" });
}

export async function generateJobPosting(payload: JobGenerateRequest): Promise<GeneratedJobPosting> {
  return request<GeneratedJobPosting>("/jobs/generate", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

/** Bulk-import CVs as applications on one of the HR user's jobs. */
export async function importApplications(jobId: number, files: File[]): Promise<CandidateUploadResponse> {
  const formData = new FormData();
  files.forEach((file) => formData.append("files", file));
  return request<CandidateUploadResponse>(`/jobs/${jobId}/applications/import`, {
    method: "POST",
    body: formData,
  });
}

export async function sendChatMessage(payload: ChatRequest): Promise<ChatResponse> {
  return request<ChatResponse>("/chat", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function getMyProfile(): Promise<CandidateProfile> {
  return request<CandidateProfile>("/candidates/me");
}

export async function updateMyProfile(name: string): Promise<CandidateProfile> {
  return request<CandidateProfile>("/candidates/me", {
    method: "PATCH",
    body: JSON.stringify({ name }),
  });
}

export async function uploadMyResume(file: File): Promise<CandidateProfile> {
  const formData = new FormData();
  formData.append("file", file);
  return request<CandidateProfile>("/candidates/me/resume", {
    method: "POST",
    body: formData,
  });
}

async function downloadFile(path: string, fallbackFilename: string): Promise<void> {
  const response = await authFetch(path);
  if (!response.ok) {
    throw new ApiError(response.status, await extractErrorMessage(response));
  }
  const blob = await response.blob();
  const disposition = response.headers.get("Content-Disposition") ?? "";
  const match = /filename="([^"]+)"/.exec(disposition);
  const filename = match ? match[1] : fallbackFilename;

  const url = window.URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
}

export async function downloadMyResume(): Promise<void> {
  await downloadFile("/candidates/me/resume", "resume.pdf");
}

export async function downloadApplicationResume(applicationId: number): Promise<void> {
  await downloadFile(`/applications/${applicationId}/resume`, "resume.pdf");
}

export async function applyToJob(jobId: number): Promise<Application> {
  return request<Application>("/applications", {
    method: "POST",
    body: JSON.stringify({ job_id: jobId }),
  });
}

export async function getMyApplications(): Promise<Application[]> {
  return request<Application[]>("/applications/me");
}

export async function getJobApplications(jobId: number): Promise<ApplicationForHR[]> {
  return request<ApplicationForHR[]>(`/jobs/${jobId}/applications`);
}

export async function updateApplicationStatus(applicationId: number, status: ApplicationStatus): Promise<ApplicationForHR> {
  return request<ApplicationForHR>(`/applications/${applicationId}/status`, {
    method: "PATCH",
    body: JSON.stringify({ status }),
  });
}

export async function runScreening(jobId: number, payload: RunScreeningRequest): Promise<ScreeningRun> {
  return request<ScreeningRun>(`/jobs/${jobId}/screening-runs`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function listScreeningRuns(jobId: number): Promise<ScreeningRunSummary[]> {
  return request<ScreeningRunSummary[]>(`/jobs/${jobId}/screening-runs`);
}

export async function getLatestScreeningRun(jobId: number): Promise<ScreeningRun> {
  return request<ScreeningRun>(`/jobs/${jobId}/screening-runs/latest`);
}

export async function getScreeningRun(jobId: number, runId: number): Promise<ScreeningRun> {
  return request<ScreeningRun>(`/jobs/${jobId}/screening-runs/${runId}`);
}

export async function getScreeningResult(jobId: number, runId: number, resultId: number): Promise<ScreeningResult> {
  return request<ScreeningResult>(`/jobs/${jobId}/screening-runs/${runId}/results/${resultId}`);
}
