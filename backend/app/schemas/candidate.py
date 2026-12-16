from datetime import datetime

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
    application_id: int | None = None
    name: str | None = None


class CandidateUploadResponse(BaseModel):
    results: list[CandidateUploadResult]


class CandidateProfileResponse(BaseModel):
    id: int
    name: str
    extracted_data: CandidateExtracted | None = None
    resume_filename: str | None = None
    has_resume: bool = False
    created_at: datetime
    updated_at: datetime | None = None

    model_config = {"from_attributes": True}


class CandidateProfileUpdateRequest(BaseModel):
    name: str = Field(..., min_length=1)
