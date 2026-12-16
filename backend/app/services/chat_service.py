import json

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.job import Job
from app.models.screening import ScreeningResult, ScreeningRun, ScreeningRunStatus
from app.services.job_service import get_owned_job
from app.services.llm_service import llm_service


class NoScreeningResultsError(Exception):
    """Raised when there is no completed screening result to answer questions about."""


def _job_context(job: Job) -> str:
    return (
        f"JOB TITLE: {job.title}\n"
        f"JOB DESCRIPTION:\n{job.description}\n\n"
        f"JOB REQUIREMENTS (JSON):\n{json.dumps(job.extracted_requirements or {}, indent=2)}"
    )


def _result_context(result: ScreeningResult) -> str:
    candidate = result.candidate
    return (
        f"CANDIDATE #{candidate.id}: {candidate.name}\n"
        f"RANK: {result.rank}\n"
        f"OVERALL SCORE: {result.overall_score} (semantic {result.semantic_score}, "
        f"skills {result.skill_score}, experience {result.experience_score})\n"
        f"CANDIDATE PROFILE (JSON):\n{json.dumps(candidate.extracted_data or {}, indent=2)}\n"
        f"SKILL ANALYSIS (JSON):\n{json.dumps(result.skill_analysis, indent=2)}\n"
        f"EXPERIENCE ANALYSIS (JSON):\n{json.dumps(result.experience_analysis, indent=2)}\n"
        f"AI ANALYSIS (JSON):\n{json.dumps(result.ai_analysis or {}, indent=2)}"
    )


async def _latest_completed_run(db: AsyncSession, job_id: int) -> ScreeningRun | None:
    return await db.scalar(
        select(ScreeningRun)
        .where(ScreeningRun.job_id == job_id, ScreeningRun.status == ScreeningRunStatus.COMPLETED)
        .options(selectinload(ScreeningRun.results).selectinload(ScreeningResult.candidate))
        .order_by(ScreeningRun.created_at.desc(), ScreeningRun.id.desc())
        .limit(1)
    )


async def answer_question(
    db: AsyncSession, job_id: int, hr_id: int, candidate_id: int | None, question: str
) -> str:
    """Answer an HR question about the job's latest completed screening run."""
    job = await get_owned_job(db, job_id, hr_id)
    run = await _latest_completed_run(db, job_id)
    if run is None or not run.results:
        raise NoScreeningResultsError("Run AI screening for this job before asking questions about candidates.")

    if candidate_id is not None:
        target = next((r for r in run.results if r.candidate_id == candidate_id), None)
        if target is None:
            raise NoScreeningResultsError(
                f"Candidate {candidate_id} is not in the latest screening results for job {job_id}."
            )
        selected = [target]
    else:
        selected = list(run.results)

    context = "\n\n---\n\n".join([_job_context(job), *[_result_context(r) for r in selected]])
    return await llm_service.answer_chat_question(context, question)
