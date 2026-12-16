import type { RecommendationLevel } from "./candidate";

export type ScreeningRunStatus = "queued" | "running" | "completed" | "failed";
export type ScreeningAiStatus = "success" | "failed";

export interface SkillAnalysis {
  matched_required_skills: string[];
  missing_required_skills: string[];
  matched_preferred_skills: string[];
  additional_skills: string[];
}

export interface ExperienceAnalysis {
  required_years: number | null;
  candidate_years: number | null;
  note: string | null;
}

export interface ScreeningAnalysis {
  summary: string;
  recommendation: RecommendationLevel;
  strengths: string[];
  missing_skills: string[];
  relevant_experience: string;
  concerns: string[];
  match_reasons: string[];
}

export interface ScreeningResult {
  id: number;
  application_id: number;
  candidate_id: number;
  candidate_name: string;
  rank: number;
  semantic_score: number;
  skill_score: number;
  experience_score: number;
  overall_score: number;
  skill_analysis: SkillAnalysis;
  experience_analysis: ExperienceAnalysis;
  ai_status: ScreeningAiStatus;
  ai_error: string | null;
  ai_analysis: ScreeningAnalysis | null;
  interview_questions: string[] | null;
}

export interface ScreeningRun {
  id: number;
  job_id: number;
  top_k: number;
  applicant_count: number;
  status: ScreeningRunStatus;
  /** Results written so far, out of min(top_k, applicant_count). */
  progress_done: number;
  error_message: string | null;
  scoring_weights: Record<string, number>;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
  results: ScreeningResult[];
}

export interface ScreeningRunSummary {
  id: number;
  job_id: number;
  top_k: number;
  applicant_count: number;
  status: ScreeningRunStatus;
  progress_done: number;
  error_message: string | null;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
}

export function isScreeningRunActive(run: Pick<ScreeningRun, "status">): boolean {
  return run.status === "queued" || run.status === "running";
}

export interface RunScreeningRequest {
  top_k: number;
}
