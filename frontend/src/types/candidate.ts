export interface CandidateUploadResult {
  filename: string;
  status: "success" | "error";
  message: string;
  candidate_id: number | null;
  name: string | null;
}

export interface CandidateUploadResponse {
  results: CandidateUploadResult[];
}

export type RecommendationLevel =
  | "Strongly Recommended"
  | "Recommended"
  | "Consider with Reservations"
  | "Not Recommended";
