export interface CandidateUploadResult {
  filename: string;
  status: "success" | "error";
  message: string;
  candidate_id: number | null;
  application_id: number | null;
  name: string | null;
}

export interface CandidateUploadResponse {
  results: CandidateUploadResult[];
}

export interface CandidateExtracted {
  name: string;
  email: string;
  current_title: string;
  years_of_experience: string;
  skills: string[];
  education: string[];
  certifications: string[];
  projects: string[];
  experience_summary: string;
}

export interface CandidateProfile {
  id: number;
  name: string;
  extracted_data: CandidateExtracted | null;
  resume_filename: string | null;
  has_resume: boolean;
  created_at: string;
  updated_at: string | null;
}

export type RecommendationLevel =
  | "Strongly Recommended"
  | "Recommended"
  | "Consider with Reservations"
  | "Not Recommended";
