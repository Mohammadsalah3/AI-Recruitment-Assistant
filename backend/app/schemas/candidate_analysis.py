from typing import Literal

from pydantic import BaseModel, Field

RecommendationLevel = Literal[
    "Strongly Recommended",
    "Recommended",
    "Consider with Reservations",
    "Not Recommended",
]


class CandidateAnalysis(BaseModel):
    ats_score: int = Field(ge=0, le=100)
    strengths: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    experience_gaps: list[str] = Field(default_factory=list)
    recommendation: RecommendationLevel
    summary: str = ""


class CandidateAnalysisResult(BaseModel):
    candidate_id: int
    candidate_name: str
    status: str
    message: str
    ats_score: int | None = None
    analysis: CandidateAnalysis | None = None


class JobAnalysisResponse(BaseModel):
    job_id: int
    job_title: str
    results: list[CandidateAnalysisResult]
