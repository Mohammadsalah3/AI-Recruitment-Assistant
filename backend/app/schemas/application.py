from datetime import datetime

from pydantic import BaseModel

from app.models.application import ApplicationStatus


class ApplicationCreateRequest(BaseModel):
    job_id: int


class ApplicationStatusUpdateRequest(BaseModel):
    status: ApplicationStatus


class ApplicationResponse(BaseModel):
    """Candidate-facing view of one of their own applications."""

    id: int
    job_id: int
    job_title: str
    job_status: str
    status: ApplicationStatus
    created_at: datetime
    updated_at: datetime | None = None

    model_config = {"from_attributes": True}


class ApplicationForHRResponse(BaseModel):
    """HR-facing view of an application to one of their jobs."""

    id: int
    job_id: int
    candidate_id: int
    candidate_name: str
    candidate_email: str | None = None
    status: ApplicationStatus
    created_at: datetime
    updated_at: datetime | None = None

    model_config = {"from_attributes": True}
