import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.job import Job
from app.models.match import Match
from app.schemas.candidate_analysis import CandidateAnalysisResult
from app.services.llm_service import LLMExtractionError, llm_service
from app.services.matching_service import JobNotFoundError

logger = logging.getLogger(__name__)


async def analyze_job_matches(
    db: AsyncSession, job_id: int, limit: int | None = None
) -> tuple[Job, list[CandidateAnalysisResult]]:
    job = await db.get(Job, job_id)
    if job is None:
        raise JobNotFoundError(f"Job {job_id} not found.")

    query = (
        select(Match)
        .where(Match.job_id == job_id)
        .options(selectinload(Match.candidate))
        .order_by(Match.ranking)
    )
    if limit is not None:
        query = query.limit(limit)

    result = await db.execute(query)
    matches = list(result.scalars().all())

    results: list[CandidateAnalysisResult] = []
    for match in matches:
        candidate = match.candidate

        try:
            analysis = await llm_service.analyze_candidate(
                job_requirements=job.extracted_requirements or {},
                candidate_profile=candidate.extracted_data or {},
                match_score=match.match_score or 0.0,
            )
        except LLMExtractionError as exc:
            logger.error("Candidate analysis failed for match %s (candidate %s): %s", match.id, candidate.id, exc)
            results.append(
                CandidateAnalysisResult(
                    candidate_id=candidate.id,
                    candidate_name=candidate.name,
                    status="error",
                    message=str(exc),
                )
            )
            continue

        existing = dict(match.analysis_json or {})
        existing["ai_analysis"] = analysis.model_dump()
        match.analysis_json = existing
        match.ats_score = float(analysis.ats_score)
        await db.commit()
        await db.refresh(match)

        results.append(
            CandidateAnalysisResult(
                candidate_id=candidate.id,
                candidate_name=candidate.name,
                status="success",
                message="Candidate analysis generated successfully.",
                ats_score=analysis.ats_score,
                analysis=analysis,
            )
        )

    return job, results
