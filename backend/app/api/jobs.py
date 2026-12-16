from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_hr_user, get_current_user
from app.api.rate_limit import AI_GENERATION_LIMIT, SCREENING_LIMIT, limit_by_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.candidate_analysis import JobAnalysisResponse
from app.schemas.job import (
    GeneratedJobPosting,
    JobCreateRequest,
    JobCreateResponse,
    JobGenerateRequest,
    JobResponse,
    JobUpdateRequest,
)
from app.schemas.match import CandidateMatchResult, JobMatchResponse, MatchAnalysis
from app.services import candidate_analysis_service, job_service, matching_service
from app.services.job_service import JobDeletionError, JobExtractionError
from app.services.llm_service import LLMExtractionError, llm_service
from app.services.matching_service import JobNotAnalyzedError, JobNotFoundError

router = APIRouter()


@router.post(
    "/jobs",
    response_model=JobCreateResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(limit_by_user(AI_GENERATION_LIMIT))],
)
async def create_job(
    payload: JobCreateRequest,
    current_user: User = Depends(get_current_hr_user),
    db: AsyncSession = Depends(get_db),
) -> JobCreateResponse:
    try:
        job = await job_service.create_job(db, payload, hr_id=current_user.id)
    except JobExtractionError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Job (id={exc.job_id}) was stored, but requirement extraction failed: {exc}",
        ) from exc

    return JobCreateResponse(job_id=job.id, job_title=job.title, message="Job description analyzed successfully.")


@router.post(
    "/jobs/generate",
    response_model=GeneratedJobPosting,
    dependencies=[Depends(limit_by_user(AI_GENERATION_LIMIT))],
)
async def generate_job(
    payload: JobGenerateRequest,
    _: User = Depends(get_current_hr_user),
) -> GeneratedJobPosting:
    try:
        return await llm_service.generate_job_posting(payload.prompt)
    except LLMExtractionError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.get("/jobs", response_model=list[JobResponse])
async def list_jobs(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[JobResponse]:
    jobs = await job_service.list_jobs_for_viewer(db, current_user)
    return [JobResponse.model_validate(job) for job in jobs]


@router.get("/jobs/{job_id}", response_model=JobResponse)
async def get_job(
    job_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> JobResponse:
    try:
        job = await job_service.get_job_for_viewer(db, job_id, current_user)
    except job_service.JobNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return JobResponse.model_validate(job)


@router.patch("/jobs/{job_id}", response_model=JobResponse)
async def update_job(
    job_id: int,
    payload: JobUpdateRequest,
    current_user: User = Depends(get_current_hr_user),
    db: AsyncSession = Depends(get_db),
) -> JobResponse:
    try:
        job = await job_service.update_job(db, job_id, current_user.id, payload)
    except job_service.JobNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return JobResponse.model_validate(job)


@router.delete("/jobs/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_job(
    job_id: int,
    current_user: User = Depends(get_current_hr_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    try:
        await job_service.delete_job(db, job_id, current_user.id)
    except job_service.JobNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except JobDeletionError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.post("/jobs/{job_id}/publish", response_model=JobResponse)
async def publish_job(
    job_id: int,
    current_user: User = Depends(get_current_hr_user),
    db: AsyncSession = Depends(get_db),
) -> JobResponse:
    try:
        job = await job_service.publish_job(db, job_id, current_user.id)
    except job_service.JobNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return JobResponse.model_validate(job)


@router.post("/jobs/{job_id}/unpublish", response_model=JobResponse)
async def unpublish_job(
    job_id: int,
    current_user: User = Depends(get_current_hr_user),
    db: AsyncSession = Depends(get_db),
) -> JobResponse:
    try:
        job = await job_service.unpublish_job(db, job_id, current_user.id)
    except job_service.JobNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return JobResponse.model_validate(job)


@router.post("/jobs/{job_id}/close", response_model=JobResponse)
async def close_job(
    job_id: int,
    current_user: User = Depends(get_current_hr_user),
    db: AsyncSession = Depends(get_db),
) -> JobResponse:
    try:
        job = await job_service.close_job(db, job_id, current_user.id)
    except job_service.JobNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return JobResponse.model_validate(job)


@router.post(
    "/jobs/{job_id}/match",
    response_model=JobMatchResponse,
    dependencies=[Depends(limit_by_user(SCREENING_LIMIT))],
)
async def match_job_candidates(
    job_id: int,
    limit: int | None = Query(default=None, ge=1),
    current_user: User = Depends(get_current_hr_user),
    db: AsyncSession = Depends(get_db),
) -> JobMatchResponse:
    try:
        job, total_considered, ranked = await matching_service.match_candidates_to_job(
            db, job_id, current_user.id, limit=limit
        )
    except JobNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except JobNotAnalyzedError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    results = [
        CandidateMatchResult(
            candidate_id=candidate.id,
            candidate_name=candidate.name,
            ranking=match.ranking,
            match_score=match.match_score,
            analysis=MatchAnalysis.model_validate(match.analysis_json),
        )
        for match, candidate in ranked
    ]
    return JobMatchResponse(
        job_id=job.id,
        job_title=job.title,
        total_candidates_considered=total_considered,
        results=results,
    )


@router.post(
    "/jobs/{job_id}/analyze",
    response_model=JobAnalysisResponse,
    dependencies=[Depends(limit_by_user(SCREENING_LIMIT))],
)
async def analyze_job_candidates(
    job_id: int,
    limit: int | None = Query(default=None, ge=1),
    current_user: User = Depends(get_current_hr_user),
    db: AsyncSession = Depends(get_db),
) -> JobAnalysisResponse:
    try:
        job, results = await candidate_analysis_service.analyze_job_matches(
            db, job_id, current_user.id, limit=limit
        )
    except JobNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    return JobAnalysisResponse(job_id=job.id, job_title=job.title, results=results)
