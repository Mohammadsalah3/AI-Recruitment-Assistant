import hashlib
import logging
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.application import Application
from app.models.candidate import Candidate
from app.models.job import Job
from app.models.screening import ScreeningAiStatus, ScreeningResult, ScreeningRun, ScreeningRunStatus
from app.services import application_service, matching_service
from app.services.application_service import ApplicationNotFoundError
from app.services.llm_service import EmbeddingError, LLMExtractionError, llm_service

logger = logging.getLogger(__name__)


class ScreeningJobNotFoundError(Exception):
    """Raised when the job does not exist, or is not owned by the requesting HR user."""


class NoApplicantsError(Exception):
    """Raised when a job has no applications to screen."""


class InvalidTopKError(Exception):
    """Raised when the requested top_k exceeds the number of applicants."""


class ScreeningRunNotFoundError(Exception):
    """Raised when a screening run (or one of its results) does not exist or isn't visible to the requester."""


def _hash_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _additional_skills(candidate_skills: list[str], matched_required: list[str], matched_preferred: list[str]) -> list[str]:
    already_matched = [*matched_required, *matched_preferred]
    candidate_n = list(dict.fromkeys(matching_service._normalize_skill(s) for s in candidate_skills if s.strip()))
    return [
        s
        for s in candidate_n
        if not any(matching_service._skill_matches(s, matched) for matched in already_matched)
    ]


async def _get_owned_job(db: AsyncSession, job_id: int, hr_id: int) -> Job:
    job = await db.get(Job, job_id)
    if job is None or job.hr_id != hr_id:
        raise ScreeningJobNotFoundError(f"Job {job_id} not found.")
    return job


async def _ensure_embeddings(db: AsyncSession, job: Job, candidates: list[Candidate]) -> str:
    """Populate/reuse cached embeddings for the job and candidates. Returns the semantic method used."""
    job_text = matching_service._job_embedding_text(job)
    job_hash = _hash_text(job_text)
    need_job = job.requirements_embedding is None or job.requirements_embedding_source_hash != job_hash

    candidate_texts = {c.id: matching_service._candidate_embedding_text(c) for c in candidates}
    candidate_hashes = {cid: _hash_text(text) for cid, text in candidate_texts.items()}
    need_candidate_ids = [
        c.id
        for c in candidates
        if c.profile_embedding is None or c.profile_embedding_source_hash != candidate_hashes[c.id]
    ]

    if not need_job and not need_candidate_ids:
        return "embedding"

    texts_to_fetch = ([job_text] if need_job else []) + [candidate_texts[cid] for cid in need_candidate_ids]

    try:
        vectors = await llm_service.get_embeddings(texts_to_fetch)
    except EmbeddingError as exc:
        logger.warning("Falling back to token-overlap similarity for job %s screening: %s", job.id, exc)
        return "fallback_token_overlap"

    offset = 0
    if need_job:
        job.requirements_embedding = vectors[0]
        job.requirements_embedding_source_hash = job_hash
        offset = 1

    by_id = {c.id: c for c in candidates}
    for cid, vector in zip(need_candidate_ids, vectors[offset:]):
        candidate = by_id[cid]
        candidate.profile_embedding = vector
        candidate.profile_embedding_source_hash = candidate_hashes[cid]

    await db.commit()
    return "embedding"


async def run_screening(db: AsyncSession, job_id: int, hr_id: int, top_k: int) -> ScreeningRun:
    try:
        applications = await application_service.list_applications_for_job(db, job_id, hr_id)
    except ApplicationNotFoundError as exc:
        raise ScreeningJobNotFoundError(str(exc)) from exc

    job = await _get_owned_job(db, job_id, hr_id)

    if not applications:
        raise NoApplicantsError("This job has no applicants to screen yet.")
    if top_k > len(applications):
        raise InvalidTopKError(f"Top K ({top_k}) cannot exceed the number of applicants ({len(applications)}).")

    candidates = [app.candidate for app in applications]
    semantic_method = await _ensure_embeddings(db, job, candidates)

    req = job.extracted_requirements or {}
    required_skills = req.get("required_skills", [])
    preferred_skills = req.get("preferred_skills", [])
    minimum_experience = req.get("minimum_experience", "")

    job_text = matching_service._job_embedding_text(job)
    scored: list[tuple[Application, float, dict, dict, float]] = []
    for application in applications:
        candidate = application.candidate
        data = candidate.extracted_data or {}

        if semantic_method == "embedding" and job.requirements_embedding and candidate.profile_embedding:
            semantic_score = matching_service._cosine_similarity(job.requirements_embedding, candidate.profile_embedding)
        else:
            candidate_text = matching_service._candidate_embedding_text(candidate)
            semantic_score = matching_service._token_overlap_similarity(job_text, candidate_text)
        semantic_clamped = max(0.0, min(1.0, semantic_score))

        skill_result = matching_service._skill_score(required_skills, preferred_skills, data.get("skills", []))
        experience_result = matching_service._experience_score(minimum_experience, data.get("years_of_experience", ""))

        overall = (
            matching_service.SEMANTIC_WEIGHT * semantic_clamped
            + matching_service.SKILL_WEIGHT * skill_result["score"]
            + matching_service.EXPERIENCE_WEIGHT * experience_result["score"]
        ) * 100

        scored.append((application, semantic_clamped, skill_result, experience_result, overall))

    scored.sort(key=lambda item: item[4], reverse=True)
    top_scored = scored[:top_k]

    run = ScreeningRun(
        job_id=job.id,
        hr_id=hr_id,
        top_k=top_k,
        applicant_count=len(applications),
        status=ScreeningRunStatus.RUNNING,
        scoring_weights={
            "semantic": matching_service.SEMANTIC_WEIGHT,
            "skills": matching_service.SKILL_WEIGHT,
            "experience": matching_service.EXPERIENCE_WEIGHT,
        },
    )
    db.add(run)
    await db.commit()
    await db.refresh(run)

    for rank, (application, semantic_score, skill_result, experience_result, overall) in enumerate(top_scored, start=1):
        candidate = application.candidate
        data = candidate.extracted_data or {}

        skill_analysis = {
            "matched_required_skills": skill_result["matched_required_skills"],
            "missing_required_skills": skill_result["missing_required_skills"],
            "matched_preferred_skills": skill_result["matched_preferred_skills"],
            "additional_skills": _additional_skills(
                data.get("skills", []), skill_result["matched_required_skills"], skill_result["matched_preferred_skills"]
            ),
        }
        experience_analysis = {
            "required_years": experience_result.get("required_years"),
            "candidate_years": experience_result.get("candidate_years"),
            "note": experience_result.get("note"),
        }

        ai_status = ScreeningAiStatus.SUCCESS
        ai_error: str | None = None
        ai_analysis: dict | None = None
        interview_questions: list[str] | None = None
        try:
            analysis = await llm_service.generate_screening_analysis(
                job_requirements=job.extracted_requirements or {},
                candidate_profile=data,
                skill_analysis=skill_analysis,
                experience_analysis=experience_analysis,
                overall_score=round(overall, 2),
            )
            questions = await llm_service.generate_interview_questions(
                job_requirements=job.extracted_requirements or {},
                candidate_profile=data,
                analysis=analysis,
            )
            ai_analysis = analysis.model_dump()
            interview_questions = questions.questions
        except LLMExtractionError as exc:
            logger.error(
                "Screening AI analysis failed for application %s (run %s): %s", application.id, run.id, exc
            )
            ai_status = ScreeningAiStatus.FAILED
            ai_error = str(exc)

        db.add(
            ScreeningResult(
                screening_run_id=run.id,
                application_id=application.id,
                candidate_id=candidate.id,
                rank=rank,
                semantic_score=round(semantic_score * 100, 2),
                skill_score=round(skill_result["score"] * 100, 2),
                experience_score=round(experience_result["score"] * 100, 2),
                overall_score=round(overall, 2),
                skill_analysis=skill_analysis,
                experience_analysis=experience_analysis,
                ai_status=ai_status,
                ai_error=ai_error,
                ai_analysis=ai_analysis,
                interview_questions=interview_questions,
            )
        )

    run.status = ScreeningRunStatus.COMPLETED
    run.completed_at = datetime.now(timezone.utc)
    await db.commit()

    return await get_run(db, job_id, hr_id, run.id)


async def list_runs(db: AsyncSession, job_id: int, hr_id: int) -> list[ScreeningRun]:
    await _get_owned_job(db, job_id, hr_id)
    result = await db.execute(
        select(ScreeningRun)
        .where(ScreeningRun.job_id == job_id)
        .order_by(ScreeningRun.created_at.desc(), ScreeningRun.id.desc())
    )
    return list(result.scalars().all())


async def get_latest_run(db: AsyncSession, job_id: int, hr_id: int) -> ScreeningRun:
    await _get_owned_job(db, job_id, hr_id)
    result = await db.execute(
        select(ScreeningRun)
        .where(ScreeningRun.job_id == job_id)
        .options(selectinload(ScreeningRun.results).selectinload(ScreeningResult.candidate))
        .order_by(ScreeningRun.created_at.desc(), ScreeningRun.id.desc())
        .limit(1)
    )
    run = result.scalars().first()
    if run is None:
        raise ScreeningRunNotFoundError(f"No screening runs found for job {job_id}.")
    return run


async def get_run(db: AsyncSession, job_id: int, hr_id: int, run_id: int) -> ScreeningRun:
    await _get_owned_job(db, job_id, hr_id)
    result = await db.execute(
        select(ScreeningRun)
        .where(ScreeningRun.id == run_id, ScreeningRun.job_id == job_id)
        .options(selectinload(ScreeningRun.results).selectinload(ScreeningResult.candidate))
    )
    run = result.scalars().first()
    if run is None:
        raise ScreeningRunNotFoundError(f"Screening run {run_id} not found for job {job_id}.")
    return run


async def get_result(db: AsyncSession, job_id: int, hr_id: int, run_id: int, result_id: int) -> ScreeningResult:
    run = await get_run(db, job_id, hr_id, run_id)
    for result in run.results:
        if result.id == result_id:
            return result
    raise ScreeningRunNotFoundError(f"Screening result {result_id} not found in run {run_id}.")
