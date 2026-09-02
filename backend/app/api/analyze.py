from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_hr_user
from app.database.session import get_db
from app.schemas.analysis import AnalyzeRequest, AnalyzeResponse
from app.services import analysis_service
from app.services.matching_service import JobNotAnalyzedError, JobNotFoundError

router = APIRouter(dependencies=[Depends(get_current_hr_user)])


@router.post("/analyze", response_model=AnalyzeResponse)
async def analyze(payload: AnalyzeRequest, db: AsyncSession = Depends(get_db)) -> AnalyzeResponse:
    try:
        job, total_candidates, top_candidates = await analysis_service.run_job_analysis(
            db, payload.job_id, top_k=payload.top_k
        )
    except JobNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except JobNotAnalyzedError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return AnalyzeResponse(
        job_id=job.id,
        job_title=job.title,
        total_candidates=total_candidates,
        top_candidates=top_candidates,
    )
