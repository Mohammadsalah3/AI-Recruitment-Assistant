import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.job import Job
from app.schemas.job import JobCreateRequest
from app.services.llm_service import LLMExtractionError, llm_service

logger = logging.getLogger(__name__)


class JobExtractionError(Exception):
    """Raised when a job was stored but requirement extraction subsequently failed."""

    def __init__(self, job_id: int, message: str) -> None:
        super().__init__(message)
        self.job_id = job_id


async def create_job(db: AsyncSession, payload: JobCreateRequest) -> Job:
    job = Job(title=payload.title, description=payload.description)
    db.add(job)
    await db.commit()
    await db.refresh(job)

    try:
        extracted = await llm_service.extract_job_requirements(payload.description)
    except LLMExtractionError as exc:
        logger.error("Requirement extraction failed for job %s: %s", job.id, exc)
        raise JobExtractionError(job.id, str(exc)) from exc

    job.extracted_requirements = extracted.model_dump()
    await db.commit()
    await db.refresh(job)
    return job
