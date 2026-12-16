from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models.application import Application, ApplicationStatus
from app.models.candidate import Candidate
from app.models.job import Job, JobStatus
from app.models.user import User, UserRole


class ProfileIncompleteError(Exception):
    """Raised when a candidate tries to apply without having uploaded a resume yet."""


class JobNotOpenError(Exception):
    """Raised when trying to apply to a job that isn't published."""


class DuplicateApplicationError(Exception):
    """Raised when a candidate has already applied to a job."""


class ApplicationNotFoundError(Exception):
    """Raised when an application does not exist, or is not visible to the requester."""


async def apply_to_job(db: AsyncSession, candidate_user_id: int, job_id: int) -> Application:
    candidate_result = await db.execute(select(Candidate).where(Candidate.user_id == candidate_user_id))
    candidate = candidate_result.scalar_one_or_none()
    if candidate is None or not candidate.has_resume_file:
        raise ProfileIncompleteError("Upload your resume before applying to jobs.")

    job = await db.get(Job, job_id)
    if job is None or job.status != JobStatus.PUBLISHED:
        raise JobNotOpenError(f"Job {job_id} is not open for applications.")

    existing = await db.execute(
        select(Application).where(Application.candidate_id == candidate.id, Application.job_id == job_id)
    )
    if existing.scalar_one_or_none() is not None:
        raise DuplicateApplicationError("You have already applied to this job.")

    application = Application(candidate_id=candidate.id, job_id=job_id, status=ApplicationStatus.APPLIED)
    db.add(application)
    try:
        await db.commit()
    except IntegrityError as exc:
        # A concurrent duplicate request can pass the check above; the unique constraint decides.
        await db.rollback()
        raise DuplicateApplicationError("You have already applied to this job.") from exc
    await db.refresh(application)
    return application


async def list_my_applications(db: AsyncSession, candidate_user_id: int) -> list[Application]:
    candidate_result = await db.execute(select(Candidate).where(Candidate.user_id == candidate_user_id))
    candidate = candidate_result.scalar_one_or_none()
    if candidate is None:
        return []

    result = await db.execute(
        select(Application)
        .options(joinedload(Application.job))
        .where(Application.candidate_id == candidate.id)
        .order_by(Application.created_at.desc())
    )
    return list(result.scalars().all())


async def list_applications_for_job(db: AsyncSession, job_id: int, hr_id: int) -> list[Application]:
    job = await db.get(Job, job_id)
    if job is None or job.hr_id != hr_id:
        raise ApplicationNotFoundError(f"Job {job_id} not found.")

    result = await db.execute(
        select(Application)
        .options(joinedload(Application.candidate))
        .where(Application.job_id == job_id)
        .order_by(Application.created_at.desc())
    )
    return list(result.scalars().all())


async def _get_application_owned_by_hr(db: AsyncSession, application_id: int, hr_id: int) -> Application:
    result = await db.execute(
        select(Application).options(joinedload(Application.job)).where(Application.id == application_id)
    )
    application = result.scalar_one_or_none()
    if application is None or application.job.hr_id != hr_id:
        raise ApplicationNotFoundError(f"Application {application_id} not found.")
    return application


async def update_application_status(
    db: AsyncSession, application_id: int, hr_id: int, new_status: ApplicationStatus
) -> Application:
    application = await _get_application_owned_by_hr(db, application_id, hr_id)
    application.status = new_status
    await db.commit()
    await db.refresh(application)
    return application


async def get_application_for_resume_access(db: AsyncSession, application_id: int, user: User) -> Application:
    result = await db.execute(
        select(Application)
        .options(joinedload(Application.candidate), joinedload(Application.job))
        .where(Application.id == application_id)
    )
    application = result.scalar_one_or_none()
    if application is None:
        raise ApplicationNotFoundError(f"Application {application_id} not found.")

    if user.role == UserRole.CANDIDATE and application.candidate.user_id == user.id:
        return application
    if user.role == UserRole.HR and application.job.hr_id == user.id:
        return application

    raise ApplicationNotFoundError(f"Application {application_id} not found.")
