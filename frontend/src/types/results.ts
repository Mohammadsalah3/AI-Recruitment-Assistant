import type { RecommendationLevel } from "./candidate";

export interface CandidateResult {
  candidate_id: number;
  rank: number;
  name: string;
  current_title: string;
  years_of_experience: string | null;
  match_score: number | null;
  ats_score: number | null;
  strengths: string[];
  gaps: string[];
  recommendation: RecommendationLevel | null;
  summary: string | null;
}

export interface JobResultsResponse {
  job_id: number;
  job_title: string;
  total_candidates: number;
  candidates: CandidateResult[];
}
