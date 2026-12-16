import logging

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_candidate_user
from app.api.files import pdf_file_response
from app.api.rate_limit import RESUME_UPLOAD_LIMIT, limit_by_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.candidate import (
    CandidateProfileResponse,
    CandidateProfileUpdateRequest,
)
from app.services import candidate_service
from app.services.candidate_service import InvalidResumeFileError
from app.services.llm_service import LLMExtractionError
from app.services.resume_parser import ResumeParsingError

logger = logging.getLogger(__name__)

router = APIRouter()


def _to_profile_response(candidate) -> CandidateProfileResponse:
    return CandidateProfileResponse(
        id=candidate.id,
        name=candidate.name,
        extracted_data=candidate.extracted_data,
        resume_filename=candidate.resume_filename,
        has_resume=candidate.has_resume_file,
        created_at=candidate.created_at,
        updated_at=candidate.updated_at,
    )


@router.get("/candidates/me", response_model=CandidateProfileResponse)
async def get_my_profile(
    current_user: User = Depends(get_current_candidate_user),
    db: AsyncSession = Depends(get_db),
) -> CandidateProfileResponse:
    candidate = await candidate_service.get_profile_by_user(db, current_user.id)
    if candidate is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No profile yet. Upload your resume to create one.")
    return _to_profile_response(candidate)


@router.patch("/candidates/me", response_model=CandidateProfileResponse)
async def update_my_profile(
    payload: CandidateProfileUpdateRequest,
    current_user: User = Depends(get_current_candidate_user),
    db: AsyncSession = Depends(get_db),
) -> CandidateProfileResponse:
    candidate = await candidate_service.update_profile_name(db, current_user, payload.name)
    return _to_profile_response(candidate)


@router.post(
    "/candidates/me/resume",
    response_model=CandidateProfileResponse,
    dependencies=[Depends(limit_by_user(RESUME_UPLOAD_LIMIT))],
)
async def upload_my_resume(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_candidate_user),
    db: AsyncSession = Depends(get_db),
) -> CandidateProfileResponse:
    filename = file.filename or "resume.pdf"
    file_bytes = await candidate_service.read_upload_limited(file)

    try:
        candidate = await candidate_service.upsert_my_resume(db, current_user, filename, file.content_type, file_bytes)
    except InvalidResumeFileError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except ResumeParsingError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except LLMExtractionError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    return _to_profile_response(candidate)


@router.get("/candidates/me/resume")
async def download_my_resume(
    current_user: User = Depends(get_current_candidate_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    candidate = await candidate_service.get_profile_by_user(db, current_user.id)
    resume_file = await candidate_service.load_resume_file(db, candidate.id) if candidate else None
    if candidate is None or not resume_file:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No resume on file.")

    return pdf_file_response(resume_file, candidate.resume_filename)
