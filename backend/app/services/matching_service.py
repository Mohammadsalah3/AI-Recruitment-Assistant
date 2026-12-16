import logging

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.candidate import Candidate
from app.models.job import Job
from app.models.match import Match
from app.services.llm_service import EmbeddingError, llm_service
from app.services.scoring import (
    EXPERIENCE_WEIGHT,
    SEMANTIC_WEIGHT,
    SKILL_WEIGHT,
)
from app.services.scoring import candidate_embedding_text as _candidate_embedding_text
from app.services.scoring import cosine_similarity as _cosine_similarity
from app.services.scoring import experience_score as _experience_score
from app.services.scoring import job_embedding_text as _job_embedding_text
from app.services.scoring import skill_score as _skill_score
from app.services.scoring import token_overlap_similarity as _token_overlap_similarity

logger = logging.getLogger(__name__)

class JobNotFoundError(Exception):
    """Raised when the job to match against does not exist."""


async def get_owned_job(db: AsyncSession, job_id: int, hr_id: int) -> Job:
    """Load a job only if it belongs to the given HR user; otherwise behave as if it doesn't exist."""
    job = await db.get(Job, job_id)
    if job is None or job.hr_id != hr_id:
        raise JobNotFoundError(f"Job {job_id} not found.")
    return job


class JobNotAnalyzedError(Exception):
    """Raised when a job has no extracted requirements to match against."""


async def match_candidates_to_job(
    db: AsyncSession, job_id: int, hr_id: int, limit: int | None = None
) -> tuple[Job, int, list[tuple[Match, Candidate]]]:
    job = await get_owned_job(db, job_id, hr_id)

    if not job.extracted_requirements:
        raise JobNotAnalyzedError(
            "This job has no extracted requirements yet. Analyze it via POST /jobs before matching."
        )

    # Only the candidates this HR user bulk-uploaded. Self-service candidate profiles reach HR
    # exclusively through applications (see screening_service), never through this pipeline.
    result = await db.execute(select(Candidate).where(Candidate.uploaded_by_id == hr_id))
    candidates = list(result.scalars().all())

    if not candidates:
        await db.execute(delete(Match).where(Match.job_id == job_id))
        await db.commit()
        return job, 0, []

    job_text = _job_embedding_text(job)
    candidate_texts = [_candidate_embedding_text(c) for c in candidates]

    try:
        vectors = await llm_service.get_embeddings([job_text, *candidate_texts])
        job_vector, candidate_vectors = vectors[0], vectors[1:]
        semantic_scores = [_cosine_similarity(job_vector, v) for v in candidate_vectors]
        semantic_method = "embedding"
    except EmbeddingError as exc:
        logger.warning("Falling back to token-overlap similarity for job %s: %s", job_id, exc)
        semantic_scores = [_token_overlap_similarity(job_text, t) for t in candidate_texts]
        semantic_method = "fallback_token_overlap"

    req = job.extracted_requirements or {}
    required_skills = req.get("required_skills", [])
    preferred_skills = req.get("preferred_skills", [])
    minimum_experience = req.get("minimum_experience", "")

    scored: list[tuple[Candidate, float, dict]] = []
    for candidate, semantic_score in zip(candidates, semantic_scores, strict=True):
        data = candidate.extracted_data or {}
        semantic_clamped = max(0.0, min(1.0, semantic_score))

        skill_result = _skill_score(required_skills, preferred_skills, data.get("skills", []))
        experience_result = _experience_score(minimum_experience, data.get("years_of_experience", ""))

        final_score = (
            SEMANTIC_WEIGHT * semantic_clamped
            + SKILL_WEIGHT * skill_result["score"]
            + EXPERIENCE_WEIGHT * experience_result["score"]
        ) * 100

        analysis = {
            "semantic_similarity": round(semantic_clamped, 4),
            "semantic_similarity_method": semantic_method,
            "skill_match": skill_result,
            "experience_match": experience_result,
            "weights": {"semantic": SEMANTIC_WEIGHT, "skills": SKILL_WEIGHT, "experience": EXPERIENCE_WEIGHT},
            "final_score": round(final_score, 2),
        }
        scored.append((candidate, final_score, analysis))

    scored.sort(key=lambda item: item[1], reverse=True)

    await db.execute(delete(Match).where(Match.job_id == job_id))

    ranked: list[tuple[Match, Candidate]] = []
    for rank, (candidate, final_score, analysis) in enumerate(scored, start=1):
        match = Match(
            job_id=job.id,
            candidate_id=candidate.id,
            ranking=rank,
            match_score=round(final_score, 2),
            analysis_json=analysis,
        )
        db.add(match)
        ranked.append((match, candidate))

    await db.commit()
    for match, _ in ranked:
        await db.refresh(match)

    total_considered = len(ranked)
    if limit is not None:
        ranked = ranked[:limit]

    return job, total_considered, ranked
