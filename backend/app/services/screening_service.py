import asyncio
import hashlib
import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload, undefer

from app.core.config import settings
from app.models.application import Application
from app.models.candidate import Candidate
from app.models.job import Job
from app.models.screening import ScreeningAiStatus, ScreeningResult, ScreeningRun, ScreeningRunStatus
from app.services import application_service, scoring
from app.services.application_service import ApplicationNotFoundError
from app.services.llm_service import EmbeddingError, LLMExtractionError, llm_service

logger = logging.getLogger(__name__)


class ScreeningJobNotFoundError(Exception):
    """Raised when the job does not exist, or is not owned by the requesting HR user."""


class NoApplicantsError(Exception):
    """Raised when a job has no applications to screen."""


class InvalidTopKError(Exception):
    """Raised when the requested top_k exceeds the number of applicants."""


class ScreeningInProgressError(Exception):
    """Raised when a job already has a queued or running screening run."""


class ScreeningRunNotFoundError(Exception):
    """Raised when a screening run (or one of its results) does not exist or isn't visible to the requester."""


def _hash_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


async def _get_owned_job(db: AsyncSession, job_id: int, hr_id: int) -> Job:
    job = await db.get(Job, job_id)
    if job is None or job.hr_id != hr_id:
        raise ScreeningJobNotFoundError(f"Job {job_id} not found.")
    return job


async def _ensure_embeddings(db: AsyncSession, job: Job, candidates: list[Candidate]) -> str:
    """Populate/reuse cached embeddings for the job and candidates. Returns the semantic method used."""
    job_text = scoring.job_embedding_text(job)
    job_hash = _hash_text(job_text)
    need_job = job.requirements_embedding is None or job.requirements_embedding_source_hash != job_hash

    candidate_texts = {c.id: scoring.candidate_embedding_text(c) for c in candidates}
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
    for cid, vector in zip(need_candidate_ids, vectors[offset:], strict=True):
        candidate = by_id[cid]
        candidate.profile_embedding = vector
        candidate.profile_embedding_source_hash = candidate_hashes[cid]

    await db.commit()
    return "embedding"


@dataclass(frozen=True)
class _ScoredApplication:
    application_id: int
    candidate_id: int
    profile: dict
    semantic: float
    skill: dict
    experience: dict
    overall: float


@dataclass(frozen=True)
class _AiOutcome:
    status: ScreeningAiStatus
    error: str | None = None
    analysis: dict | None = None
    questions: list[str] | None = None


def _now() -> datetime:
    return datetime.now(UTC)


def _scoring_weights() -> dict:
    return {
        "semantic": scoring.SEMANTIC_WEIGHT,
        "skills": scoring.SKILL_WEIGHT,
        "experience": scoring.EXPERIENCE_WEIGHT,
    }


async def enqueue_screening(db: AsyncSession, job_id: int, hr_id: int, top_k: int) -> ScreeningRun:
    """Validate the request and queue a run; the worker (app/worker.py) does the actual screening."""
    try:
        applications = await application_service.list_applications_for_job(db, job_id, hr_id)
    except ApplicationNotFoundError as exc:
        raise ScreeningJobNotFoundError(str(exc)) from exc

    if not applications:
        raise NoApplicantsError("This job has no applicants to screen yet.")
    if top_k > len(applications):
        raise InvalidTopKError(f"Top K ({top_k}) cannot exceed the number of applicants ({len(applications)}).")

    in_progress = await db.scalar(
        select(ScreeningRun.id).where(
            ScreeningRun.job_id == job_id,
            ScreeningRun.status.in_([ScreeningRunStatus.QUEUED, ScreeningRunStatus.RUNNING]),
        )
    )
    if in_progress is not None:
        raise ScreeningInProgressError("A screening run for this job is already in progress.")

    run = ScreeningRun(
        job_id=job_id,
        hr_id=hr_id,
        top_k=top_k,
        applicant_count=len(applications),
        status=ScreeningRunStatus.QUEUED,
        scoring_weights=_scoring_weights(),
    )
    db.add(run)
    await db.commit()
    return await get_run(db, job_id, hr_id, run.id)


async def claim_next_run(db: AsyncSession) -> int | None:
    """Atomically take the oldest queued run. SKIP LOCKED lets several workers poll safely."""
    run_id = await db.scalar(
        select(ScreeningRun.id)
        .where(ScreeningRun.status == ScreeningRunStatus.QUEUED)
        .order_by(ScreeningRun.created_at, ScreeningRun.id)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if run_id is None:
        await db.rollback()
        return None

    now = _now()
    await db.execute(
        update(ScreeningRun)
        .where(ScreeningRun.id == run_id)
        .values(
            status=ScreeningRunStatus.RUNNING,
            started_at=now,
            heartbeat_at=now,
            progress_done=0,
            attempts=ScreeningRun.attempts + 1,
        )
    )
    await db.commit()
    return run_id


async def requeue_stale_runs(db: AsyncSession) -> int:
    """Recover runs whose worker died (no heartbeat for SCREENING_STALE_AFTER_SECONDS): queue them
    again, or fail them once they have used up SCREENING_MAX_ATTEMPTS."""
    cutoff = _now() - timedelta(seconds=settings.SCREENING_STALE_AFTER_SECONDS)
    stale = list(
        (
            await db.scalars(
                select(ScreeningRun)
                .where(ScreeningRun.status == ScreeningRunStatus.RUNNING, ScreeningRun.heartbeat_at < cutoff)
                .with_for_update(skip_locked=True)
            )
        ).all()
    )
    for run in stale:
        await db.execute(delete(ScreeningResult).where(ScreeningResult.screening_run_id == run.id))
        run.progress_done = 0
        if run.attempts >= settings.SCREENING_MAX_ATTEMPTS:
            run.status = ScreeningRunStatus.FAILED
            run.error_message = "Screening stopped responding repeatedly and was abandoned. Please run it again."
            run.completed_at = _now()
            logger.error("Screening run %s failed after %s attempts", run.id, run.attempts)
        else:
            run.status = ScreeningRunStatus.QUEUED
            logger.warning("Re-queued stale screening run %s (attempt %s)", run.id, run.attempts)
    await db.commit()
    return len(stale)


async def requeue_run(db: AsyncSession, run_id: int) -> None:
    """Put a run that was interrupted on purpose (worker shutdown) back in the queue."""
    await db.rollback()
    await db.execute(delete(ScreeningResult).where(ScreeningResult.screening_run_id == run_id))
    await db.execute(
        update(ScreeningRun)
        .where(ScreeningRun.id == run_id, ScreeningRun.status == ScreeningRunStatus.RUNNING)
        .values(status=ScreeningRunStatus.QUEUED, progress_done=0, attempts=ScreeningRun.attempts - 1)
    )
    await db.commit()


async def process_run(db: AsyncSession, run_id: int) -> None:
    """Screen a claimed run to completion. Never raises for an ordinary failure: the run is marked
    FAILED with a user-safe message instead, so it can't be left RUNNING forever."""
    try:
        await _execute_run(db, run_id)
    except asyncio.CancelledError:
        await asyncio.shield(requeue_run(db, run_id))
        raise
    except _RunFailed as exc:
        await _fail_run(db, run_id, str(exc))
    except Exception:
        logger.exception("Screening run %s failed unexpectedly", run_id)
        await _fail_run(db, run_id, "Screening failed unexpectedly. Please try again.")


class _RunFailed(Exception):
    """A run can't proceed for a reason worth showing the HR user."""


async def _fail_run(db: AsyncSession, run_id: int, message: str) -> None:
    await db.rollback()
    await db.execute(
        update(ScreeningRun)
        .where(ScreeningRun.id == run_id)
        .values(status=ScreeningRunStatus.FAILED, error_message=message[:1000], completed_at=_now())
    )
    await db.commit()


async def _execute_run(db: AsyncSession, run_id: int) -> None:
    run = await db.get(ScreeningRun, run_id)
    if run is None or run.status != ScreeningRunStatus.RUNNING:
        logger.warning("Screening run %s is not claimable (missing or not running); skipping", run_id)
        return
    # Embeddings are deferred on the models; load them here, where scoring needs them.
    # populate_existing makes the undefer apply even if the objects are already in the session.
    job = await db.get(Job, run.job_id, options=[undefer(Job.requirements_embedding)], populate_existing=True)
    if job is None:
        raise _RunFailed("The job for this screening run no longer exists.")

    # Applicants as of processing time (top_k was validated at enqueue, and the count only grows).
    applications = list(
        (
            await db.scalars(
                select(Application)
                .options(joinedload(Application.candidate).undefer(Candidate.profile_embedding))
                .where(Application.job_id == job.id)
                .execution_options(populate_existing=True)
            )
        ).all()
    )
    if not applications:
        raise _RunFailed("This job has no applicants to screen.")

    scored = await _score_applications(db, job, applications)
    top = scored[: min(run.top_k, len(scored))]

    # A previous attempt may have written some results before its worker died.
    await db.execute(delete(ScreeningResult).where(ScreeningResult.screening_run_id == run.id))
    run.applicant_count = len(applications)
    run.progress_done = 0
    run.heartbeat_at = _now()
    await db.commit()

    job_requirements = job.extracted_requirements or {}
    semaphore = asyncio.Semaphore(settings.SCREENING_AI_CONCURRENCY)

    async def analyze(rank: int, item: _ScoredApplication) -> tuple[int, _ScoredApplication, _AiOutcome]:
        # Network only; database writes happen one at a time in the loop below.
        async with semaphore:
            return rank, item, await _generate_ai_outcome(job_requirements, item)

    tasks = [asyncio.create_task(analyze(rank, item)) for rank, item in enumerate(top, start=1)]
    try:
        for next_done in asyncio.as_completed(tasks):
            rank, item, outcome = await next_done
            db.add(_build_result(run.id, rank, item, outcome))
            run.progress_done += 1
            run.heartbeat_at = _now()
            await db.commit()
    finally:
        for task in tasks:
            task.cancel()

    run.status = ScreeningRunStatus.COMPLETED
    run.completed_at = _now()
    await db.commit()
    logger.info("Screening run %s completed: %s results from %s applicants", run.id, len(top), len(applications))


async def _score_applications(db: AsyncSession, job: Job, applications: list[Application]) -> list[_ScoredApplication]:
    candidates = [app.candidate for app in applications]
    semantic_method = await _ensure_embeddings(db, job, candidates)

    req = job.extracted_requirements or {}
    required_skills = req.get("required_skills", [])
    preferred_skills = req.get("preferred_skills", [])
    minimum_experience = req.get("minimum_experience", "")
    job_text = scoring.job_embedding_text(job)

    scored: list[_ScoredApplication] = []
    for application in applications:
        candidate = application.candidate
        data = candidate.extracted_data or {}

        if semantic_method == "embedding" and job.requirements_embedding and candidate.profile_embedding:
            semantic = scoring.cosine_similarity(job.requirements_embedding, candidate.profile_embedding)
        else:
            semantic = scoring.token_overlap_similarity(job_text, scoring.candidate_embedding_text(candidate))
        semantic = max(0.0, min(1.0, semantic))

        skill = scoring.skill_score(required_skills, preferred_skills, data.get("skills", []))
        experience = scoring.experience_score(minimum_experience, data.get("years_of_experience", ""))
        overall = (
            scoring.SEMANTIC_WEIGHT * semantic
            + scoring.SKILL_WEIGHT * skill["score"]
            + scoring.EXPERIENCE_WEIGHT * experience["score"]
        ) * 100

        scored.append(
            _ScoredApplication(
                application_id=application.id,
                candidate_id=candidate.id,
                profile=dict(data),
                semantic=semantic,
                skill=skill,
                experience=experience,
                overall=overall,
            )
        )

    # Ties break on application id so reruns over the same data rank identically.
    scored.sort(key=lambda item: (-item.overall, item.application_id))
    return scored


def _skill_analysis(item: _ScoredApplication) -> dict:
    return {
        "matched_required_skills": item.skill["matched_required_skills"],
        "missing_required_skills": item.skill["missing_required_skills"],
        "matched_preferred_skills": item.skill["matched_preferred_skills"],
        "additional_skills": scoring.additional_skills(
            item.profile.get("skills", []),
            item.skill["matched_required_skills"],
            item.skill["matched_preferred_skills"],
        ),
    }


def _experience_analysis(item: _ScoredApplication) -> dict:
    return {
        "required_years": item.experience.get("required_years"),
        "candidate_years": item.experience.get("candidate_years"),
        "note": item.experience.get("note"),
    }


async def _generate_ai_outcome(job_requirements: dict, item: _ScoredApplication) -> _AiOutcome:
    try:
        analysis = await llm_service.generate_screening_analysis(
            job_requirements=job_requirements,
            candidate_profile=item.profile,
            skill_analysis=_skill_analysis(item),
            experience_analysis=_experience_analysis(item),
            overall_score=round(item.overall, 2),
        )
        questions = await llm_service.generate_interview_questions(
            job_requirements=job_requirements,
            candidate_profile=item.profile,
            analysis=analysis,
        )
    except LLMExtractionError as exc:
        logger.error("Screening AI analysis failed for application %s: %s", item.application_id, exc)
        return _AiOutcome(status=ScreeningAiStatus.FAILED, error=str(exc))
    return _AiOutcome(
        status=ScreeningAiStatus.SUCCESS, analysis=analysis.model_dump(), questions=questions.questions
    )


def _build_result(run_id: int, rank: int, item: _ScoredApplication, outcome: _AiOutcome) -> ScreeningResult:
    return ScreeningResult(
        screening_run_id=run_id,
        application_id=item.application_id,
        candidate_id=item.candidate_id,
        rank=rank,
        semantic_score=round(item.semantic * 100, 2),
        skill_score=round(item.skill["score"] * 100, 2),
        experience_score=round(item.experience["score"] * 100, 2),
        overall_score=round(item.overall, 2),
        skill_analysis=_skill_analysis(item),
        experience_analysis=_experience_analysis(item),
        ai_status=outcome.status,
        ai_error=outcome.error,
        ai_analysis=outcome.analysis,
        interview_questions=outcome.questions,
    )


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
