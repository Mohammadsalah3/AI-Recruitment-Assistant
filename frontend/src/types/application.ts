export type ApplicationStatus = "applied" | "screening" | "shortlisted" | "interview" | "rejected";

export interface Application {
  id: number;
  job_id: number;
  job_title: string;
  job_status: string;
  status: ApplicationStatus;
  created_at: string;
  updated_at: string | null;
}

export interface ApplicationForHR {
  id: number;
  job_id: number;
  candidate_id: number;
  candidate_name: string;
  candidate_email: string | null;
  status: ApplicationStatus;
  created_at: string;
  updated_at: string | null;
}

export interface ApplicationCreateRequest {
  job_id: number;
}
