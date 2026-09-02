from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.models.job import JobStatus

WorkType = Literal["remote", "hybrid", "onsite"]


class JobCreateRequest(BaseModel):
    title: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    responsibilities: list[str] = Field(default_factory=list)
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    required_experience: str | None = None
    education_requirement: str | None = None
    location: str | None = None
    work_type: WorkType | None = None
    screening_questions: list[str] = Field(default_factory=list)

    @field_validator("title", "description")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be empty or whitespace-only")
        return value


class JobUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1)
    description: str | None = Field(default=None, min_length=1)
    responsibilities: list[str] | None = None
    required_skills: list[str] | None = None
    preferred_skills: list[str] | None = None
    required_experience: str | None = None
    education_requirement: str | None = None
    location: str | None = None
    work_type: WorkType | None = None
    screening_questions: list[str] | None = None

    @field_validator("title", "description")
    @classmethod
    def not_blank(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("must not be empty or whitespace-only")
        return value


class JobResponse(BaseModel):
    id: int
    title: str
    description: str
    responsibilities: list[str] = Field(default_factory=list)
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    required_experience: str | None = None
    education_requirement: str | None = None
    location: str | None = None
    work_type: str | None = None
    screening_questions: list[str] = Field(default_factory=list)
    status: JobStatus
    hr_id: int | None = None
    created_at: datetime
    updated_at: datetime | None = None

    model_config = {"from_attributes": True}


class JobCreateResponse(BaseModel):
    job_id: int
    job_title: str
    message: str


class ExtractedRequirements(BaseModel):
    job_title: str = ""
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    minimum_experience: str = ""
    education: str = ""
    responsibilities: list[str] = Field(default_factory=list)
    soft_skills: list[str] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)


class JobGenerateRequest(BaseModel):
    prompt: str = Field(..., min_length=1)

    @field_validator("prompt")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be empty or whitespace-only")
        return value


class GeneratedJobPosting(BaseModel):
    title: str = ""
    description: str = ""
    responsibilities: list[str] = Field(default_factory=list)
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    required_experience: str = ""
    education_requirement: str = ""
    screening_questions: list[str] = Field(default_factory=list)
