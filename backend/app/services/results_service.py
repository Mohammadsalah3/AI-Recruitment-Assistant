from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.job import Job
from app.models.match import Match
from app.schemas.results import CandidateResult
from app.services.matching_service import JobNotFoundError


async def get_job_results(
    db: AsyncSession, job_id: int, limit: int | None = None
) -> tuple[Job, int, list[CandidateResult]]:
    job = await db.get(Job, job_id)
    if job is None:
        raise JobNotFoundError(f"Job {job_id} not found.")

    query = (
        select(Match)
        .where(Match.job_id == job_id)
        .options(selectinload(Match.candidate))
        .order_by(Match.ranking)
    )
    result = await db.execute(query)
    matches = list(result.scalars().all())
    total_candidates = len(matches)

    if limit is not None:
        matches = matches[:limit]

    candidates: list[CandidateResult] = []
    for match in matches:
        candidate = match.candidate
        data = candidate.extracted_data or {}
        ai_analysis = (match.analysis_json or {}).get("ai_analysis") or {}

        candidates.append(
            CandidateResult(
                candidate_id=candidate.id,
                rank=match.ranking,
                name=candidate.name,
                current_title=data.get("current_title", "") or "",
                years_of_experience=data.get("years_of_experience") or None,
                match_score=match.match_score,
                ats_score=match.ats_score,
                strengths=ai_analysis.get("strengths", []),
                gaps=[*ai_analysis.get("missing_skills", []), *ai_analysis.get("experience_gaps", [])],
                recommendation=ai_analysis.get("recommendation"),
                summary=ai_analysis.get("summary") or None,
            )
        )

    return job, total_candidates, candidates
