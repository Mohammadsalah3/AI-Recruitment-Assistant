from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

RecommendationLevel = Literal[
    "Strongly Recommended",
    "Recommended",
    "Consider with Reservations",
    "Not Recommended",
]


class ScreeningAnalysis(BaseModel):
    """AI-generated hiring insight for one candidate, grounded in the deterministic scoring."""

    summary: str = ""
    recommendation: RecommendationLevel
    strengths: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    relevant_experience: str = ""
    concerns: list[str] = Field(default_factory=list)
    match_reasons: list[str] = Field(default_factory=list)


class InterviewQuestions(BaseModel):
    questions: list[str] = Field(default_factory=list)


class SkillAnalysis(BaseModel):
    matched_required_skills: list[str] = Field(default_factory=list)
    missing_required_skills: list[str] = Field(default_factory=list)
    matched_preferred_skills: list[str] = Field(default_factory=list)
    additional_skills: list[str] = Field(default_factory=list)


class ExperienceAnalysis(BaseModel):
    required_years: float | None = None
    candidate_years: float | None = None
    note: str | None = None


class RunScreeningRequest(BaseModel):
    top_k: int = Field(..., ge=1, le=50)


class ScreeningResultResponse(BaseModel):
    id: int
    application_id: int
    candidate_id: int
    candidate_name: str
    rank: int
    semantic_score: float
    skill_score: float
    experience_score: float
    overall_score: float
    skill_analysis: SkillAnalysis
    experience_analysis: ExperienceAnalysis
    ai_status: str
    ai_error: str | None = None
    ai_analysis: ScreeningAnalysis | None = None
    interview_questions: list[str] | None = None

    model_config = {"from_attributes": True}


class ScreeningRunResponse(BaseModel):
    id: int
    job_id: int
    top_k: int
    applicant_count: int
    status: str
    # Results written so far out of min(top_k, applicant_count); lets the UI show progress.
    progress_done: int = 0
    error_message: str | None = None
    scoring_weights: dict
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    results: list[ScreeningResultResponse] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class ScreeningRunSummaryResponse(BaseModel):
    id: int
    job_id: int
    top_k: int
    applicant_count: int
    status: str
    progress_done: int = 0
    error_message: str | None = None
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None

    model_config = {"from_attributes": True}
