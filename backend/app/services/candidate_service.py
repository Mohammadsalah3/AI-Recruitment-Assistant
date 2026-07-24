import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.candidate import Candidate
from app.schemas.candidate import CandidateUploadResult
from app.services.llm_service import LLMExtractionError, llm_service
from app.services.resume_parser import ResumeParsingError, extract_text

logger = logging.getLogger(__name__)

_ALLOWED_CONTENT_TYPES = {"application/pdf"}


async def process_resume_upload(db: AsyncSession, filename: str, content_type: str | None, file_bytes: bytes) -> CandidateUploadResult:
    filename = filename or "unknown.pdf"

    if not file_bytes:
        return CandidateUploadResult(filename=filename, status="error", message="Uploaded file is empty.")

    if not filename.lower().endswith(".pdf") and content_type not in _ALLOWED_CONTENT_TYPES:
        return CandidateUploadResult(filename=filename, status="error", message="Only PDF files are supported.")

    try:
        resume_text = extract_text(file_bytes)
    except ResumeParsingError as exc:
        logger.warning("Failed to parse resume %s: %s", filename, exc)
        return CandidateUploadResult(filename=filename, status="error", message=str(exc))

    try:
        extracted = await llm_service.extract_candidate_data(resume_text)
    except LLMExtractionError as exc:
        logger.error("Failed to extract candidate data from %s: %s", filename, exc)
        return CandidateUploadResult(filename=filename, status="error", message=str(exc))

    candidate_name = extracted.name.strip() if extracted.name.strip() else filename

    candidate = Candidate(name=candidate_name, resume_text=resume_text, extracted_data=extracted.model_dump())
    db.add(candidate)
    await db.commit()
    await db.refresh(candidate)

    return CandidateUploadResult(
        filename=filename,
        status="success",
        message="Resume processed successfully.",
        candidate_id=candidate.id,
        name=candidate.name,
    )
