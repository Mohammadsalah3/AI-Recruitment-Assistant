from pydantic import BaseModel, Field


class CandidateResult(BaseModel):
    candidate_id: int
    rank: int
    name: str
    current_title: str
    years_of_experience: str | None = None
    match_score: float | None = None
    ats_score: float | None = None
    strengths: list[str] = Field(default_factory=list)
    gaps: list[str] = Field(default_factory=list)
    recommendation: str | None = None
    summary: str | None = None


class JobResultsResponse(BaseModel):
    job_id: int
    job_title: str
    total_candidates: int
    candidates: list[CandidateResult]
