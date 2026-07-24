import json

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.job import Job
from app.models.match import Match
from app.services.llm_service import llm_service
from app.services.matching_service import JobNotFoundError


class CandidateNotMatchedError(Exception):
    """Raised when a chat question references a candidate with no Match against this job."""


def _job_context(job: Job) -> str:
    req = job.extracted_requirements or {}
    return (
        f"JOB TITLE: {job.title}\n"
        f"JOB DESCRIPTION:\n{job.description}\n\n"
        f"EXTRACTED JOB REQUIREMENTS (JSON):\n{json.dumps(req, indent=2)}"
    )


def _match_context(match: Match) -> str:
    candidate = match.candidate
    data = candidate.extracted_data or {}
    return (
        f"CANDIDATE #{candidate.id}: {candidate.name}\n"
        f"CANDIDATE PROFILE (JSON):\n{json.dumps(data, indent=2)}\n"
        f"RANK: {match.ranking}\n"
        f"MATCH SCORE: {match.match_score}\n"
        f"ATS SCORE: {match.ats_score}\n"
        f"MATCH ANALYSIS (JSON):\n{json.dumps(match.analysis_json or {}, indent=2)}"
    )


async def answer_question(db: AsyncSession, job_id: int, candidate_id: int | None, question: str) -> str:
    job = await db.get(Job, job_id)
    if job is None:
        raise JobNotFoundError(f"Job {job_id} not found.")

    result = await db.execute(
        select(Match)
        .where(Match.job_id == job_id)
        .options(selectinload(Match.candidate))
        .order_by(Match.ranking)
    )
    matches = list(result.scalars().all())

    if candidate_id is not None:
        target = next((m for m in matches if m.candidate_id == candidate_id), None)
        if target is None:
            raise CandidateNotMatchedError(f"Candidate {candidate_id} has not been matched to job {job_id} yet.")
        context = "\n\n---\n\n".join([_job_context(job), _match_context(target)])
    else:
        if not matches:
            raise CandidateNotMatchedError(f"No candidates have been matched to job {job_id} yet.")
        context = "\n\n---\n\n".join([_job_context(job), *[_match_context(m) for m in matches]])

    return await llm_service.answer_chat_question(context, question)
