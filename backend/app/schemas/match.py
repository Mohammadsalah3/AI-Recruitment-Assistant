from pydantic import BaseModel


class SkillMatchDetail(BaseModel):
    score: float
    matched_required_skills: list[str]
    missing_required_skills: list[str]
    matched_preferred_skills: list[str]
    note: str | None = None


class ExperienceMatchDetail(BaseModel):
    score: float
    required_years: float | None
    candidate_years: float | None
    note: str | None = None


class MatchAnalysis(BaseModel):
    semantic_similarity: float
    semantic_similarity_method: str
    skill_match: SkillMatchDetail
    experience_match: ExperienceMatchDetail
    weights: dict[str, float]
    final_score: float


class CandidateMatchResult(BaseModel):
    candidate_id: int
    candidate_name: str
    ranking: int
    match_score: float
    analysis: MatchAnalysis


class JobMatchResponse(BaseModel):
    job_id: int
    job_title: str
    total_candidates_considered: int
    results: list[CandidateMatchResult]
