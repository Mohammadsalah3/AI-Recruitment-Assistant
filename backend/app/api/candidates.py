import logging

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_hr_user
from app.database.session import get_db
from app.schemas.candidate import CandidateUploadResponse, CandidateUploadResult
from app.services import candidate_service

logger = logging.getLogger(__name__)

router = APIRouter(dependencies=[Depends(get_current_hr_user)])


@router.post("/candidates/upload", response_model=CandidateUploadResponse)
async def upload_candidates(
    files: list[UploadFile] = File(...),
    db: AsyncSession = Depends(get_db),
) -> CandidateUploadResponse:
    if not files:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="At least one PDF file must be provided.")

    results: list[CandidateUploadResult] = []
    for file in files:
        filename = file.filename or "unknown.pdf"
        try:
            file_bytes = await file.read()
            result = await candidate_service.process_resume_upload(db, filename, file.content_type, file_bytes)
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
