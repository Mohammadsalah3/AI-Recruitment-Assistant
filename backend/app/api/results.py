from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_hr_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.results import JobResultsResponse
from app.services import results_service
from app.services.matching_service import JobNotFoundError

router = APIRouter()


@router.get("/results/{job_id}", response_model=JobResultsResponse)
async def get_results(
    job_id: int = Path(..., gt=0),
    limit: int | None = Query(default=None, ge=1),
    current_user: User = Depends(get_current_hr_user),
    db: AsyncSession = Depends(get_db),
) -> JobResultsResponse:
    try:
        job, total_candidates, candidates = await results_service.get_job_results(
            db, job_id, current_user.id, limit=limit
        )
    except JobNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    return JobResultsResponse(
        job_id=job.id,
        job_title=job.title,
        total_candidates=total_candidates,
        candidates=candidates,
    )
