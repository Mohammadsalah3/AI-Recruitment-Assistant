import type { RecommendationLevel } from "./candidate";

export interface AnalyzeRequest {
  job_id: number;
  top_k: number;
}

export interface CandidateAnalysis {
  ats_score: number;
  strengths: string[];
  missing_skills: string[];
  experience_gaps: string[];
  recommendation: RecommendationLevel;
  summary: string;
}

export interface AnalyzeTopCandidate {
  candidate_id: number;
  candidate_name: string;
  ranking: number;
  match_score: number | null;
  ats_score: number | null;
  analysis: CandidateAnalysis | null;
}

export interface AnalyzeResponse {
  job_id: number;
  job_title: string;
  total_candidates: number;
  top_candidates: AnalyzeTopCandidate[];
}
