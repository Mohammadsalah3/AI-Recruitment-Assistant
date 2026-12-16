"""A deterministic stand-in for the AI providers, for end-to-end tests and offline development.

Enabled with LLM_PROVIDER=fake (refused outside development/test). It makes no network calls and
costs nothing. Documents are read as simple "Key: value" lines, so a test controls exactly what is
extracted, for example a CV containing:

    Name: Dana Ortiz
    Title: Backend Engineer
    Experience: 7 years
    Skills: Python, FastAPI, PostgreSQL
"""

import re

from app.schemas.candidate import CandidateExtracted
from app.schemas.job import ExtractedRequirements, GeneratedJobPosting
from app.schemas.screening import InterviewQuestions, ScreeningAnalysis
from app.services.llm_service import EmbeddingError, LLMService

_FIELD = re.compile(r"^\s*([A-Za-z][A-Za-z ]*?)\s*:\s*(.+?)\s*$")


def _fields(text: str) -> dict[str, str]:
    """Collect "Key: value" lines, keyed by lower-case key (first occurrence wins)."""
    found: dict[str, str] = {}
    for line in text.splitlines():
        match = _FIELD.match(line)
        if match:
            found.setdefault(match.group(1).strip().lower(), match.group(2))
    return found


def _list(value: str | None) -> list[str]:
    return [item.strip() for item in (value or "").split(",") if item.strip()]


class FakeLLMService(LLMService):
    """Same interface as LLMService; every answer is derived from its input."""

    async def extract_job_requirements(self, description: str) -> ExtractedRequirements:
        f = _fields(description)
        return ExtractedRequirements(
            job_title=f.get("title", ""),
            required_skills=_list(f.get("required skills")),
            preferred_skills=_list(f.get("preferred skills")),
            minimum_experience=f.get("experience", ""),
            education=f.get("education", ""),
            responsibilities=_list(f.get("responsibilities")),
        )

    async def extract_candidate_data(self, resume_text: str) -> CandidateExtracted:
        f = _fields(resume_text)
        first_line = next((line.strip() for line in resume_text.splitlines() if line.strip()), "")
        return CandidateExtracted(
            name=f.get("name", first_line[:80]),
            email=f.get("email", ""),
            current_title=f.get("title", ""),
            years_of_experience=f.get("experience", ""),
            skills=_list(f.get("skills")),
            education=_list(f.get("education")),
            certifications=_list(f.get("certifications")),
            projects=_list(f.get("projects")),
            experience_summary=f.get("summary", ""),
        )

    async def generate_job_posting(self, prompt: str) -> GeneratedJobPosting:
        return GeneratedJobPosting(
            title="Draft role",
            description=f"Draft written by the test AI provider from: {prompt}",
            responsibilities=["Build and maintain services"],
            required_skills=["Python"],
            preferred_skills=["Docker"],
            required_experience="2 years",
            education_requirement="",
            screening_questions=["Why this role?", "What are you proudest of building?", "How do you test your work?"],
        )

    async def generate_screening_analysis(
        self,
        job_requirements: dict,
        candidate_profile: dict,
        skill_analysis: dict,
        experience_analysis: dict,
        overall_score: float,
    ) -> ScreeningAnalysis:
        if overall_score >= 75:
            recommendation = "Strongly Recommended"
        elif overall_score >= 55:
            recommendation = "Recommended"
        elif overall_score >= 35:
            recommendation = "Consider with Reservations"
        else:
            recommendation = "Not Recommended"
        name = candidate_profile.get("name") or "This candidate"
        matched = skill_analysis.get("matched_required_skills", [])
        missing = skill_analysis.get("missing_required_skills", [])
        return ScreeningAnalysis(
            summary=f"{name} matches {len(matched)} of {len(matched) + len(missing)} required skills (test AI provider).",
            recommendation=recommendation,
            strengths=matched,
            missing_skills=missing,
            relevant_experience=str(candidate_profile.get("years_of_experience", "")),
            concerns=[f"No {skill}" for skill in missing],
            match_reasons=[f"Has {skill}" for skill in matched],
        )

    async def generate_interview_questions(
        self, job_requirements: dict, candidate_profile: dict, analysis: ScreeningAnalysis
    ) -> InterviewQuestions:
        name = candidate_profile.get("name") or "the candidate"
        return InterviewQuestions(questions=[f"Question {i} for {name}" for i in range(1, 6)])

    async def answer_chat_question(self, context: str, question: str) -> str:
        return f"Test AI answer to: {question}"

    async def get_embeddings(self, texts: list[str]) -> list[list[float]]:
        # Screening falls back to its deterministic word-overlap similarity.
        raise EmbeddingError("The test AI provider has no embeddings.")
