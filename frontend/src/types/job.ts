export type JobStatus = "draft" | "published" | "closed";
export type WorkType = "remote" | "hybrid" | "onsite";

export interface JobCreateRequest {
  title: string;
  description: string;
  responsibilities?: string[];
  required_skills?: string[];
  preferred_skills?: string[];
  required_experience?: string | null;
  education_requirement?: string | null;
  location?: string | null;
  work_type?: WorkType | null;
  screening_questions?: string[];
}

export interface JobCreateResponse {
  job_id: number;
  job_title: string;
  message: string;
}

export interface JobUpdateRequest {
  title?: string;
  description?: string;
  responsibilities?: string[];
  required_skills?: string[];
  preferred_skills?: string[];
  required_experience?: string | null;
  education_requirement?: string | null;
  location?: string | null;
  work_type?: WorkType | null;
  screening_questions?: string[];
}

export interface Job {
  id: number;
  title: string;
  description: string;
  responsibilities: string[];
  required_skills: string[];
  preferred_skills: string[];
  required_experience: string | null;
  education_requirement: string | null;
  location: string | null;
  work_type: WorkType | null;
  screening_questions: string[];
  status: JobStatus;
  hr_id: number | null;
  created_at: string;
  updated_at: string | null;
}

export interface JobGenerateRequest {
  prompt: string;
}

export interface GeneratedJobPosting {
  title: string;
  description: string;
  responsibilities: string[];
  required_skills: string[];
  preferred_skills: string[];
  required_experience: string;
  education_requirement: string;
  screening_questions: string[];
}
