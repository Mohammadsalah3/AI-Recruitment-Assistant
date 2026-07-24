import type { AnalyzeRequest, AnalyzeResponse } from "@/types/analysis";
import type { ChatRequest, ChatResponse } from "@/types/chat";
import type { CandidateUploadResponse } from "@/types/candidate";
import type { JobCreateRequest, JobCreateResponse } from "@/types/job";
import type { JobResultsResponse } from "@/types/results";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";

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
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers: {
      ...(isFormData ? {} : { "Content-Type": "application/json" }),
      ...options.headers,
    },
  });

  if (!response.ok) {
    throw new ApiError(response.status, await extractErrorMessage(response));
  }

  return (await response.json()) as T;
}

export async function createJob(payload: JobCreateRequest): Promise<JobCreateResponse> {
  return request<JobCreateResponse>("/jobs", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function uploadCandidates(files: File[]): Promise<CandidateUploadResponse> {
  const formData = new FormData();
  files.forEach((file) => formData.append("files", file));
  return request<CandidateUploadResponse>("/candidates/upload", {
    method: "POST",
    body: formData,
  });
}

export async function analyzeJob(payload: AnalyzeRequest): Promise<AnalyzeResponse> {
  return request<AnalyzeResponse>("/analyze", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function getJobResults(jobId: number, limit?: number): Promise<JobResultsResponse> {
  const query = limit ? `?limit=${limit}` : "";
  return request<JobResultsResponse>(`/results/${jobId}${query}`);
}

export async function sendChatMessage(payload: ChatRequest): Promise<ChatResponse> {
  return request<ChatResponse>("/chat", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
