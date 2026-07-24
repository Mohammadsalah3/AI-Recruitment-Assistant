import logging
import math
import re
from collections import Counter

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.candidate import Candidate
from app.models.job import Job
from app.models.match import Match
from app.services.llm_service import EmbeddingError, llm_service

logger = logging.getLogger(__name__)

SEMANTIC_WEIGHT = 0.5
SKILL_WEIGHT = 0.3
EXPERIENCE_WEIGHT = 0.2

_PREFERRED_SKILL_WEIGHT = 0.5
_YEARS_PATTERN = re.compile(r"(\d+(?:\.\d+)?)")


class JobNotFoundError(Exception):
    """Raised when the job to match against does not exist."""


class JobNotAnalyzedError(Exception):
    """Raised when a job has no extracted requirements to match against."""


def _normalize_skill(skill: str) -> str:
    return skill.strip().lower()


def _skill_matches(a: str, b: str) -> bool:
    return a == b or a in b or b in a


def _skill_score(required: list[str], preferred: list[str], candidate_skills: list[str]) -> dict:
    required_n = [_normalize_skill(s) for s in required if s.strip()]
    preferred_n = [_normalize_skill(s) for s in preferred if s.strip()]
    candidate_n = [_normalize_skill(s) for s in candidate_skills if s.strip()]

    matched_required = [s for s in required_n if any(_skill_matches(s, c) for c in candidate_n)]
    matched_preferred = [s for s in preferred_n if any(_skill_matches(s, c) for c in candidate_n)]

    total_weight = len(required_n) * 1.0 + len(preferred_n) * _PREFERRED_SKILL_WEIGHT
    if total_weight == 0:
        return {
            "score": 0.0,
            "matched_required_skills": [],
            "missing_required_skills": [],
            "matched_preferred_skills": [],
            "note": "Job has no extracted skill requirements to compare against.",
        }

    achieved = len(matched_required) * 1.0 + len(matched_preferred) * _PREFERRED_SKILL_WEIGHT
    score = min(1.0, achieved / total_weight)

    return {
        "score": score,
        "matched_required_skills": matched_required,
        "missing_required_skills": [s for s in required_n if s not in matched_required],
        "matched_preferred_skills": matched_preferred,
    }


def _parse_years(text: str | None) -> float | None:
    if not text:
        return None
    match = _YEARS_PATTERN.search(text)
    if not match:
        return None
    return float(match.group(1))


def _experience_score(required_text: str | None, candidate_text: str | None) -> dict:
    required_years = _parse_years(required_text)
    candidate_years = _parse_years(candidate_text)

    if required_years is None or candidate_years is None:
        return {
            "score": 0.0,
            "required_years": required_years,
            "candidate_years": candidate_years,
            "note": "Could not parse a numeric years-of-experience value to compare.",
        }

    score = 1.0 if required_years <= 0 else min(1.0, candidate_years / required_years)
    return {"score": score, "required_years": required_years, "candidate_years": candidate_years}


def _cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def _token_overlap_similarity(text_a: str, text_b: str) -> float:
    tokens_a = Counter(re.findall(r"[a-z0-9]+", text_a.lower()))
    tokens_b = Counter(re.findall(r"[a-z0-9]+", text_b.lower()))
    if not tokens_a or not tokens_b:
        return 0.0
    common = set(tokens_a) & set(tokens_b)
    dot = sum(tokens_a[t] * tokens_b[t] for t in common)
    norm_a = math.sqrt(sum(v * v for v in tokens_a.values()))
    norm_b = math.sqrt(sum(v * v for v in tokens_b.values()))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def _job_embedding_text(job: Job) -> str:
    req = job.extracted_requirements or {}
    parts = [
        job.title,
        " ".join(req.get("required_skills", [])),
        " ".join(req.get("preferred_skills", [])),
        " ".join(req.get("responsibilities", [])),
        req.get("minimum_experience", "") or "",
        req.get("education", "") or "",
    ]
    text = "\n".join(p for p in parts if p)
    return text or job.description


def _candidate_embedding_text(candidate: Candidate) -> str:
    data = candidate.extracted_data or {}
    parts = [
        data.get("current_title", "") or "",
        " ".join(data.get("skills", [])),
        data.get("experience_summary", "") or "",
        " ".join(data.get("projects", [])),
    ]
    text = "\n".join(p for p in parts if p)
    return text or candidate.resume_text


async def match_candidates_to_job(
    db: AsyncSession, job_id: int, limit: int | None = None
) -> tuple[Job, int, list[tuple[Match, Candidate]]]:
    job = await db.get(Job, job_id)
    if job is None:
        raise JobNotFoundError(f"Job {job_id} not found.")

    if not job.extracted_requirements:
        raise JobNotAnalyzedError(
            "This job has no extracted requirements yet. Analyze it via POST /jobs before matching."
        )

    result = await db.execute(select(Candidate))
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
    for candidate, semantic_score in zip(candidates, semantic_scores):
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
