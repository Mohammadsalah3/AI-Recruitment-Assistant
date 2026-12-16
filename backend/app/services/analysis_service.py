import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.job import Job
from app.models.match import Match
from app.schemas.analysis import TopCandidateResult
from app.schemas.candidate_analysis import CandidateAnalysis
from app.services import candidate_analysis_service, matching_service

logger = logging.getLogger(__name__)

DEFAULT_TOP_K = 3


async def run_job_analysis(
    db: AsyncSession, job_id: int, hr_id: int, top_k: int = DEFAULT_TOP_K
) -> tuple[Job, int, list[TopCandidateResult]]:
    job, total_considered, _ = await matching_service.match_candidates_to_job(db, job_id, hr_id, limit=top_k)

    if total_considered == 0:
        return job, 0, []

    await candidate_analysis_service.analyze_job_matches(db, job_id, hr_id, limit=top_k)

    query = (
        select(Match)
        .where(Match.job_id == job_id)
        .options(selectinload(Match.candidate))
        .order_by(Match.ranking)
        .limit(top_k)
    )
    result = await db.execute(query)
    top_matches = list(result.scalars().all())

    top_candidates: list[TopCandidateResult] = []
    for match in top_matches:
        candidate = match.candidate
        ai_analysis_data = (match.analysis_json or {}).get("ai_analysis")
        analysis = CandidateAnalysis.model_validate(ai_analysis_data) if ai_analysis_data else None

        top_candidates.append(
            TopCandidateResult(
                candidate_id=candidate.id,
                candidate_name=candidate.name,
                ranking=match.ranking,
                match_score=match.match_score,
                ats_score=match.ats_score,
                analysis=analysis,
            )
        )

    return job, total_considered, top_candidates
