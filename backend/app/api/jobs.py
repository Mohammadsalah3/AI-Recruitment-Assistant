from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import get_db
from app.schemas.candidate_analysis import JobAnalysisResponse
from app.schemas.job import JobCreateRequest, JobCreateResponse
from app.schemas.match import CandidateMatchResult, JobMatchResponse, MatchAnalysis
from app.services import candidate_analysis_service, job_service, matching_service
from app.services.job_service import JobExtractionError
from app.services.matching_service import JobNotAnalyzedError, JobNotFoundError

router = APIRouter()


@router.post("/jobs", response_model=JobCreateResponse, status_code=status.HTTP_201_CREATED)
async def create_job(payload: JobCreateRequest, db: AsyncSession = Depends(get_db)) -> JobCreateResponse:
    try:
        job = await job_service.create_job(db, payload)
    except JobExtractionError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Job (id={exc.job_id}) was stored, but requirement extraction failed: {exc}",
        ) from exc

    return JobCreateResponse(job_id=job.id, job_title=job.title, message="Job description analyzed successfully.")


@router.post("/jobs/{job_id}/match", response_model=JobMatchResponse)
async def match_job_candidates(
    job_id: int,
    limit: int | None = Query(default=None, ge=1),
    db: AsyncSession = Depends(get_db),
) -> JobMatchResponse:
    try:
        job, total_considered, ranked = await matching_service.match_candidates_to_job(db, job_id, limit=limit)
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


@router.post("/jobs/{job_id}/analyze", response_model=JobAnalysisResponse)
async def analyze_job_candidates(
    job_id: int,
    limit: int | None = Query(default=None, ge=1),
    db: AsyncSession = Depends(get_db),
) -> JobAnalysisResponse:
    try:
        job, results = await candidate_analysis_service.analyze_job_matches(db, job_id, limit=limit)
    except JobNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    return JobAnalysisResponse(job_id=job.id, job_title=job.title, results=results)
