import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.job import Job, JobStatus
from app.models.user import User, UserRole
from app.schemas.job import JobCreateRequest, JobUpdateRequest
from app.services.llm_service import LLMExtractionError, llm_service

logger = logging.getLogger(__name__)


class JobExtractionError(Exception):
    """Raised when a job was stored but requirement extraction subsequently failed."""

    def __init__(self, job_id: int, message: str) -> None:
        super().__init__(message)
        self.job_id = job_id


class JobNotFoundError(Exception):
    """Raised when a job does not exist, or is not visible/owned by the requesting user."""


class JobDeletionError(Exception):
    """Raised when a job cannot be deleted in its current state."""


def _build_extracted_requirements(job: Job) -> dict:
    """Derive the legacy matching-pipeline requirements blob from a job's structured fields."""
    return {
        "job_title": job.title,
        "required_skills": job.required_skills or [],
        "preferred_skills": job.preferred_skills or [],
        "minimum_experience": job.required_experience or "",
        "education": job.education_requirement or "",
        "responsibilities": job.responsibilities or [],
        "soft_skills": [],
        "certifications": [],
        "languages": [],
    }


async def create_job(db: AsyncSession, payload: JobCreateRequest, hr_id: int) -> Job:
    job = Job(
        title=payload.title,
        description=payload.description,
        responsibilities=payload.responsibilities,
        required_skills=payload.required_skills,
        preferred_skills=payload.preferred_skills,
        required_experience=payload.required_experience,
        education_requirement=payload.education_requirement,
        location=payload.location,
        work_type=payload.work_type,
        screening_questions=payload.screening_questions,
        status=JobStatus.DRAFT,
        hr_id=hr_id,
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)

    has_structured_requirements = bool(
        job.required_skills or job.preferred_skills or job.required_experience or job.responsibilities
    )
    if has_structured_requirements:
        job.extracted_requirements = _build_extracted_requirements(job)
        await db.commit()
        await db.refresh(job)
        return job

    try:
        extracted = await llm_service.extract_job_requirements(payload.description)
    except LLMExtractionError as exc:
        logger.error("Requirement extraction failed for job %s: %s", job.id, exc)
        raise JobExtractionError(job.id, str(exc)) from exc

    job.extracted_requirements = extracted.model_dump()
    await db.commit()
    await db.refresh(job)
    return job


async def list_jobs_for_viewer(db: AsyncSession, user: User) -> list[Job]:
    if user.role == UserRole.HR:
        stmt = select(Job).where(Job.hr_id == user.id).order_by(Job.created_at.desc())
    else:
        stmt = select(Job).where(Job.status == JobStatus.PUBLISHED).order_by(Job.created_at.desc())
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_job_for_viewer(db: AsyncSession, job_id: int, user: User) -> Job:
    job = await db.get(Job, job_id)
    if job is None:
        raise JobNotFoundError(f"Job {job_id} not found.")
    if job.status == JobStatus.PUBLISHED:
        return job
    if user.role == UserRole.HR and job.hr_id == user.id:
        return job
    raise JobNotFoundError(f"Job {job_id} not found.")


async def _get_owned_job(db: AsyncSession, job_id: int, hr_id: int) -> Job:
    stmt = select(Job).where(Job.id == job_id, Job.hr_id == hr_id)
    result = await db.execute(stmt)
    job = result.scalar_one_or_none()
    if job is None:
        raise JobNotFoundError(f"Job {job_id} not found.")
    return job


async def update_job(db: AsyncSession, job_id: int, hr_id: int, payload: JobUpdateRequest) -> Job:
    job = await _get_owned_job(db, job_id, hr_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(job, field, value)
    await db.commit()
    await db.refresh(job)
    return job


async def publish_job(db: AsyncSession, job_id: int, hr_id: int) -> Job:
    job = await _get_owned_job(db, job_id, hr_id)
    if not job.extracted_requirements:
        job.extracted_requirements = _build_extracted_requirements(job)
    job.status = JobStatus.PUBLISHED
    await db.commit()
    await db.refresh(job)
    return job


async def unpublish_job(db: AsyncSession, job_id: int, hr_id: int) -> Job:
    job = await _get_owned_job(db, job_id, hr_id)
    job.status = JobStatus.DRAFT
    await db.commit()
    await db.refresh(job)
    return job


async def close_job(db: AsyncSession, job_id: int, hr_id: int) -> Job:
    job = await _get_owned_job(db, job_id, hr_id)
    job.status = JobStatus.CLOSED
    await db.commit()
    await db.refresh(job)
    return job


async def delete_job(db: AsyncSession, job_id: int, hr_id: int) -> None:
    job = await _get_owned_job(db, job_id, hr_id)
    if job.status == JobStatus.PUBLISHED:
        raise JobDeletionError("Unpublish the job before deleting it.")
    await db.delete(job)
    await db.commit()
