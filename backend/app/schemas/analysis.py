from pydantic import BaseModel, Field

from app.schemas.candidate_analysis import CandidateAnalysis


class AnalyzeRequest(BaseModel):
    job_id: int = Field(..., gt=0)
    top_k: int = Field(default=3, ge=1, le=50)


class TopCandidateResult(BaseModel):
    candidate_id: int
    candidate_name: str
    ranking: int
    match_score: float | None = None
    ats_score: float | None = None
    analysis: CandidateAnalysis | None = None


class AnalyzeResponse(BaseModel):
    job_id: int
    job_title: str
    total_candidates: int
    top_candidates: list[TopCandidateResult]
