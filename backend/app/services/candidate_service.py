import logging

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.application import Application, ApplicationStatus
from app.models.candidate import Candidate
from app.models.job import Job
from app.models.user import User
from app.schemas.candidate import CandidateExtracted, CandidateUploadResult
from app.services.llm_service import LLMExtractionError, llm_service
from app.services.resume_parser import ResumeParsingError, extract_text

logger = logging.getLogger(__name__)

MAX_RESUME_SIZE_BYTES = 5 * 1024 * 1024
MAX_FILES_PER_BULK_UPLOAD = 20
PDF_CONTENT_TYPE = "application/pdf"
# The PDF spec allows the "%PDF-" header anywhere in the first 1024 bytes.
_PDF_MAGIC = b"%PDF-"
_PDF_MAGIC_SEARCH_WINDOW = 1024


class InvalidResumeFileError(Exception):
    """Raised when an uploaded file is not an acceptable PDF resume."""


async def read_upload_limited(file: UploadFile) -> bytes:
    """Read at most MAX_RESUME_SIZE_BYTES + 1 bytes, so an oversized upload is never pulled into
    memory in full; _validate_resume_file then rejects anything over the limit."""
    return await file.read(MAX_RESUME_SIZE_BYTES + 1)


def _validate_resume_file(filename: str, content_type: str | None, file_bytes: bytes) -> None:
    # The client-supplied filename and content type are untrusted, so the file's own bytes decide
    # whether it is a PDF. content_type is accepted for API compatibility but deliberately unused.
    if not file_bytes:
        raise InvalidResumeFileError("Uploaded file is empty.")
    if len(file_bytes) > MAX_RESUME_SIZE_BYTES:
        raise InvalidResumeFileError("Uploaded file exceeds the 5MB size limit.")
    if _PDF_MAGIC not in file_bytes[:_PDF_MAGIC_SEARCH_WINDOW]:
        raise InvalidResumeFileError("Only PDF files are supported.")


async def _parse_and_extract(file_bytes: bytes) -> tuple[str, CandidateExtracted]:
    """Shared PDF-parse + LLM-extraction step used by both HR bulk upload and candidate self-service."""
    resume_text = extract_text(file_bytes)
    extracted = await llm_service.extract_candidate_data(resume_text)
    return resume_text, extracted


async def import_resume_as_application(
    db: AsyncSession, job: Job, filename: str, content_type: str | None, file_bytes: bytes
) -> CandidateUploadResult:
    """HR bulk import: turn one CV into a candidate owned by the job's HR user plus an application
    on that job, so it goes through the same screening pipeline as self-service applicants."""
    filename = filename or "unknown.pdf"

    try:
        _validate_resume_file(filename, content_type, file_bytes)
    except InvalidResumeFileError as exc:
        return CandidateUploadResult(filename=filename, status="error", message=str(exc))

    try:
        resume_text, extracted = await _parse_and_extract(file_bytes)
    except ResumeParsingError as exc:
        logger.warning("Failed to parse resume %s: %s", filename, exc)
        return CandidateUploadResult(filename=filename, status="error", message=str(exc))
    except LLMExtractionError as exc:
        logger.error("Failed to extract candidate data from %s: %s", filename, exc)
        return CandidateUploadResult(filename=filename, status="error", message=str(exc))

    candidate = Candidate(
        name=extracted.name.strip() or filename,
        resume_text=resume_text,
        extracted_data=extracted.model_dump(),
        uploaded_by_id=job.hr_id,
        resume_file=file_bytes,
        resume_filename=filename,
        resume_content_type=PDF_CONTENT_TYPE,
    )
    db.add(candidate)
    await db.flush()
    application = Application(candidate_id=candidate.id, job_id=job.id, status=ApplicationStatus.APPLIED)
    db.add(application)
    await db.commit()

    return CandidateUploadResult(
        filename=filename,
        status="success",
        message="Resume imported.",
        candidate_id=candidate.id,
        application_id=application.id,
        name=candidate.name,
    )


async def load_resume_file(db: AsyncSession, candidate_id: int) -> bytes | None:
    """Fetch the stored PDF bytes (deferred on the model, so only loaded where they are served)."""
    return await db.scalar(select(Candidate.resume_file).where(Candidate.id == candidate_id))


async def get_profile_by_user(db: AsyncSession, user_id: int) -> Candidate | None:
    result = await db.execute(select(Candidate).where(Candidate.user_id == user_id))
    return result.scalar_one_or_none()


async def update_profile_name(db: AsyncSession, user: User, name: str) -> Candidate:
    candidate = await get_profile_by_user(db, user.id)
    if candidate is None:
        candidate = Candidate(user_id=user.id, name=name, resume_text="")
        db.add(candidate)
    else:
        candidate.name = name
    await db.commit()
    await db.refresh(candidate)
    return candidate


async def upsert_my_resume(
    db: AsyncSession, user: User, filename: str, content_type: str | None, file_bytes: bytes
) -> Candidate:
    """Parse an uploaded PDF and create/update the calling candidate's profile with it.

    Raises InvalidResumeFileError, ResumeParsingError, or LLMExtractionError on failure.
    """
    filename = filename or "resume.pdf"
    _validate_resume_file(filename, content_type, file_bytes)
    resume_text, extracted = await _parse_and_extract(file_bytes)

    candidate = await get_profile_by_user(db, user.id)
    name = extracted.name.strip() or user.full_name
    if candidate is None:
        candidate = Candidate(user_id=user.id, name=name)
        db.add(candidate)
    else:
        candidate.name = name

    candidate.resume_text = resume_text
    candidate.extracted_data = extracted.model_dump()
    candidate.resume_file = file_bytes
    candidate.resume_filename = filename
    # Never store the client's content type: it would be echoed back on download, letting an
    # uploader get e.g. text/html served from the API origin.
    candidate.resume_content_type = PDF_CONTENT_TYPE

    await db.commit()
    await db.refresh(candidate)
    return candidate
