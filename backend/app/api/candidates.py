import logging

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_hr_user
from app.api.rate_limit import RESUME_UPLOAD_LIMIT, limit_by_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.candidate import CandidateUploadResponse, CandidateUploadResult
from app.services import candidate_service
from app.services.candidate_service import MAX_FILES_PER_BULK_UPLOAD

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post(
    "/candidates/upload",
    response_model=CandidateUploadResponse,
    dependencies=[Depends(limit_by_user(RESUME_UPLOAD_LIMIT))],
)
async def upload_candidates(
    files: list[UploadFile] = File(...),
    current_user: User = Depends(get_current_hr_user),
    db: AsyncSession = Depends(get_db),
) -> CandidateUploadResponse:
    if not files:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="At least one PDF file must be provided.")
    if len(files) > MAX_FILES_PER_BULK_UPLOAD:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"At most {MAX_FILES_PER_BULK_UPLOAD} files can be uploaded at once.",
        )

    results: list[CandidateUploadResult] = []
    for file in files:
        filename = file.filename or "unknown.pdf"
        try:
            file_bytes = await candidate_service.read_upload_limited(file)
            result = await candidate_service.process_resume_upload(
                db, current_user.id, filename, file.content_type, file_bytes
            )
        except Exception:
            logger.exception("Unexpected error processing uploaded file %s", filename)
            await db.rollback()
            result = CandidateUploadResult(
                filename=filename,
                status="error",
                message="Unexpected error while processing this file.",
            )
        results.append(result)

    return CandidateUploadResponse(results=results)
