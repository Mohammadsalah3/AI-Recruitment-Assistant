import logging

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_candidate_user, get_current_hr_user, get_current_user
from app.api.files import pdf_file_response
from app.api.rate_limit import RESUME_UPLOAD_LIMIT, limit_by_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.application import (
    ApplicationCreateRequest,
    ApplicationForHRResponse,
    ApplicationResponse,
    ApplicationStatusUpdateRequest,
)
from app.schemas.candidate import CandidateUploadResponse, CandidateUploadResult
from app.services import application_service, candidate_service, job_service
from app.services.application_service import (
    ApplicationNotFoundError,
    DuplicateApplicationError,
    JobNotOpenError,
    ProfileIncompleteError,
)

logger = logging.getLogger(__name__)

router = APIRouter()


def _to_response(application) -> ApplicationResponse:
    return ApplicationResponse(
        id=application.id,
        job_id=application.job_id,
        job_title=application.job.title,
        job_status=application.job.status.value,
        status=application.status,
        created_at=application.created_at,
        updated_at=application.updated_at,
    )


def _to_hr_response(application) -> ApplicationForHRResponse:
    extracted = application.candidate.extracted_data or {}
    return ApplicationForHRResponse(
        id=application.id,
        job_id=application.job_id,
        candidate_id=application.candidate_id,
        candidate_name=application.candidate.name,
        candidate_email=extracted.get("email") or None,
        status=application.status,
        created_at=application.created_at,
        updated_at=application.updated_at,
    )


@router.post("/applications", response_model=ApplicationResponse, status_code=status.HTTP_201_CREATED)
async def apply_to_job(
    payload: ApplicationCreateRequest,
    current_user: User = Depends(get_current_candidate_user),
    db: AsyncSession = Depends(get_db),
) -> ApplicationResponse:
    try:
        application = await application_service.apply_to_job(db, current_user.id, payload.job_id)
    except ProfileIncompleteError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except JobNotOpenError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except DuplicateApplicationError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    await db.refresh(application, attribute_names=["job"])
    return _to_response(application)


@router.get("/applications/me", response_model=list[ApplicationResponse])
async def list_my_applications(
    current_user: User = Depends(get_current_candidate_user),
    db: AsyncSession = Depends(get_db),
) -> list[ApplicationResponse]:
    applications = await application_service.list_my_applications(db, current_user.id)
    return [_to_response(app_) for app_ in applications]


@router.get("/jobs/{job_id}/applications", response_model=list[ApplicationForHRResponse])
async def list_job_applications(
    job_id: int,
    current_user: User = Depends(get_current_hr_user),
    db: AsyncSession = Depends(get_db),
) -> list[ApplicationForHRResponse]:
    try:
        applications = await application_service.list_applications_for_job(db, job_id, current_user.id)
    except ApplicationNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return [_to_hr_response(app_) for app_ in applications]


@router.patch("/applications/{application_id}/status", response_model=ApplicationForHRResponse)
async def update_application_status(
    application_id: int,
    payload: ApplicationStatusUpdateRequest,
    current_user: User = Depends(get_current_hr_user),
    db: AsyncSession = Depends(get_db),
) -> ApplicationForHRResponse:
    try:
        application = await application_service.update_application_status(
            db, application_id, current_user.id, payload.status
        )
    except ApplicationNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    await db.refresh(application, attribute_names=["candidate"])
    return _to_hr_response(application)


@router.get("/applications/{application_id}/resume")
async def download_application_resume(
    application_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    try:
        application = await application_service.get_application_for_resume_access(db, application_id, current_user)
    except ApplicationNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    candidate = application.candidate
    resume_file = await candidate_service.load_resume_file(db, candidate.id)
    if not resume_file:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No resume on file for this application.")

    return pdf_file_response(resume_file, candidate.resume_filename)


@router.post(
    "/jobs/{job_id}/applications/import",
    response_model=CandidateUploadResponse,
    dependencies=[Depends(limit_by_user(RESUME_UPLOAD_LIMIT))],
)
async def import_applications(
    job_id: int,
    files: list[UploadFile] = File(...),
    current_user: User = Depends(get_current_hr_user),
    db: AsyncSession = Depends(get_db),
) -> CandidateUploadResponse:
    """Bulk-import CVs as applications on one of the HR user's jobs (the job may be a draft)."""
    try:
        job = await job_service.get_owned_job(db, job_id, current_user.id)
    except job_service.JobNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    if not files:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="At least one PDF file must be provided.")
    if len(files) > candidate_service.MAX_FILES_PER_BULK_UPLOAD:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"At most {candidate_service.MAX_FILES_PER_BULK_UPLOAD} files can be uploaded at once.",
        )

    results: list[CandidateUploadResult] = []
    for file in files:
        filename = file.filename or "unknown.pdf"
        try:
            file_bytes = await candidate_service.read_upload_limited(file)
            result = await candidate_service.import_resume_as_application(
                db, job, filename, file.content_type, file_bytes
            )
        except Exception:
            logger.exception("Unexpected error importing %s into job %s", filename, job_id)
            await db.rollback()
            result = CandidateUploadResult(
                filename=filename, status="error", message="Unexpected error while processing this file."
            )
        results.append(result)
    return CandidateUploadResponse(results=results)
