from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_hr_user
from app.api.rate_limit import SCREENING_LIMIT, limit_by_user
from app.database.session import get_db
from app.models.screening import ScreeningResult, ScreeningRun
from app.models.user import User
from app.schemas.screening import (
    ExperienceAnalysis,
    RunScreeningRequest,
    ScreeningAnalysis,
    ScreeningResultResponse,
    ScreeningRunResponse,
    ScreeningRunSummaryResponse,
    SkillAnalysis,
)
from app.services import screening_service
from app.services.screening_service import (
    InvalidTopKError,
    NoApplicantsError,
    ScreeningInProgressError,
    ScreeningJobNotFoundError,
    ScreeningRunNotFoundError,
)

router = APIRouter()


def _to_result_response(result: ScreeningResult) -> ScreeningResultResponse:
    return ScreeningResultResponse(
        id=result.id,
        application_id=result.application_id,
        candidate_id=result.candidate_id,
        candidate_name=result.candidate.name,
        rank=result.rank,
        semantic_score=result.semantic_score,
        skill_score=result.skill_score,
        experience_score=result.experience_score,
        overall_score=result.overall_score,
        skill_analysis=SkillAnalysis.model_validate(result.skill_analysis),
        experience_analysis=ExperienceAnalysis.model_validate(result.experience_analysis),
        ai_status=result.ai_status.value,
        ai_error=result.ai_error,
        ai_analysis=ScreeningAnalysis.model_validate(result.ai_analysis) if result.ai_analysis else None,
        interview_questions=result.interview_questions,
    )


def _to_run_response(run: ScreeningRun) -> ScreeningRunResponse:
    return ScreeningRunResponse(
        id=run.id,
        job_id=run.job_id,
        top_k=run.top_k,
        applicant_count=run.applicant_count,
        status=run.status.value,
        progress_done=run.progress_done,
        error_message=run.error_message,
        scoring_weights=run.scoring_weights or {},
        created_at=run.created_at,
        started_at=run.started_at,
        completed_at=run.completed_at,
        results=[_to_result_response(r) for r in run.results],
    )


def _to_summary_response(run: ScreeningRun) -> ScreeningRunSummaryResponse:
    return ScreeningRunSummaryResponse(
        id=run.id,
        job_id=run.job_id,
        top_k=run.top_k,
        applicant_count=run.applicant_count,
        status=run.status.value,
        progress_done=run.progress_done,
        error_message=run.error_message,
        created_at=run.created_at,
        started_at=run.started_at,
        completed_at=run.completed_at,
    )


@router.post(
    "/jobs/{job_id}/screening-runs",
    response_model=ScreeningRunResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(limit_by_user(SCREENING_LIMIT))],
)
async def run_screening(
    job_id: int,
    payload: RunScreeningRequest,
    current_user: User = Depends(get_current_hr_user),
    db: AsyncSession = Depends(get_db),
) -> ScreeningRunResponse:
    """Queue a screening run. It is processed by the background worker: poll
    GET /jobs/{job_id}/screening-runs/{run_id} until status is "completed" or "failed"."""
    try:
        run = await screening_service.enqueue_screening(db, job_id, current_user.id, payload.top_k)
    except ScreeningJobNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except NoApplicantsError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except InvalidTopKError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except ScreeningInProgressError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return _to_run_response(run)


@router.get("/jobs/{job_id}/screening-runs", response_model=list[ScreeningRunSummaryResponse])
async def list_screening_runs(
    job_id: int,
    current_user: User = Depends(get_current_hr_user),
    db: AsyncSession = Depends(get_db),
) -> list[ScreeningRunSummaryResponse]:
    try:
        runs = await screening_service.list_runs(db, job_id, current_user.id)
    except ScreeningJobNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return [_to_summary_response(run) for run in runs]


@router.get("/jobs/{job_id}/screening-runs/latest", response_model=ScreeningRunResponse)
async def get_latest_screening_run(
    job_id: int,
    current_user: User = Depends(get_current_hr_user),
    db: AsyncSession = Depends(get_db),
) -> ScreeningRunResponse:
    try:
        run = await screening_service.get_latest_run(db, job_id, current_user.id)
    except (ScreeningJobNotFoundError, ScreeningRunNotFoundError) as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return _to_run_response(run)


@router.get("/jobs/{job_id}/screening-runs/{run_id}", response_model=ScreeningRunResponse)
async def get_screening_run(
    job_id: int,
    run_id: int,
    current_user: User = Depends(get_current_hr_user),
    db: AsyncSession = Depends(get_db),
) -> ScreeningRunResponse:
    try:
        run = await screening_service.get_run(db, job_id, current_user.id, run_id)
    except (ScreeningJobNotFoundError, ScreeningRunNotFoundError) as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return _to_run_response(run)


@router.get("/jobs/{job_id}/screening-runs/{run_id}/results/{result_id}", response_model=ScreeningResultResponse)
async def get_screening_result(
    job_id: int,
    run_id: int,
    result_id: int,
    current_user: User = Depends(get_current_hr_user),
    db: AsyncSession = Depends(get_db),
) -> ScreeningResultResponse:
    try:
        result = await screening_service.get_result(db, job_id, current_user.id, run_id, result_id)
    except (ScreeningJobNotFoundError, ScreeningRunNotFoundError) as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return _to_result_response(result)
