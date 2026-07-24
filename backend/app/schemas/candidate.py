from pydantic import BaseModel, Field


class CandidateExtracted(BaseModel):
    name: str = ""
    email: str = ""
    current_title: str = ""
    years_of_experience: str = ""
    skills: list[str] = Field(default_factory=list)
    education: list[str] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    projects: list[str] = Field(default_factory=list)
    experience_summary: str = ""


class CandidateUploadResult(BaseModel):
    filename: str
    status: str
    message: str
    candidate_id: int | None = None
    name: str | None = None


class CandidateUploadResponse(BaseModel):
    results: list[CandidateUploadResult]
