import json
import logging
from typing import TypeVar

import anthropic
import openai
from pydantic import BaseModel, ValidationError

from app.core.config import settings
from app.schemas.candidate import CandidateExtracted
from app.schemas.candidate_analysis import CandidateAnalysis
from app.schemas.job import ExtractedRequirements

logger = logging.getLogger(__name__)

ModelT = TypeVar("ModelT", bound=BaseModel)

_JOB_EXTRACTION_TOOL_NAME = "extract_job_requirements"
_JOB_EXTRACTION_TOOL = {
    "name": _JOB_EXTRACTION_TOOL_NAME,
    "description": "Extract structured hiring requirements from a job description.",
    "input_schema": {
        "type": "object",
        "properties": {
            "job_title": {"type": "string"},
            "required_skills": {"type": "array", "items": {"type": "string"}},
            "preferred_skills": {"type": "array", "items": {"type": "string"}},
            "minimum_experience": {"type": "string"},
            "education": {"type": "string"},
            "responsibilities": {"type": "array", "items": {"type": "string"}},
            "soft_skills": {"type": "array", "items": {"type": "string"}},
            "certifications": {"type": "array", "items": {"type": "string"}},
            "languages": {"type": "array", "items": {"type": "string"}},
        },
        "required": [
            "job_title",
            "required_skills",
            "preferred_skills",
            "minimum_experience",
            "education",
            "responsibilities",
            "soft_skills",
            "certifications",
            "languages",
        ],
    },
}

_CANDIDATE_EXTRACTION_TOOL_NAME = "extract_candidate_data"
_CANDIDATE_EXTRACTION_TOOL = {
    "name": _CANDIDATE_EXTRACTION_TOOL_NAME,
    "description": "Extract structured candidate information from a resume/CV.",
    "input_schema": {
        "type": "object",
        "properties": {
            "name": {"type": "string"},
            "email": {"type": "string"},
            "current_title": {"type": "string"},
            "years_of_experience": {"type": "string"},
            "skills": {"type": "array", "items": {"type": "string"}},
            "education": {"type": "array", "items": {"type": "string"}},
            "certifications": {"type": "array", "items": {"type": "string"}},
            "projects": {"type": "array", "items": {"type": "string"}},
            "experience_summary": {"type": "string"},
        },
        "required": [
            "name",
            "email",
            "current_title",
            "years_of_experience",
            "skills",
            "education",
            "certifications",
            "projects",
            "experience_summary",
        ],
    },
}


_CANDIDATE_ANALYSIS_TOOL_NAME = "generate_candidate_analysis"
_CANDIDATE_ANALYSIS_TOOL = {
    "name": _CANDIDATE_ANALYSIS_TOOL_NAME,
    "description": "Generate a structured hiring analysis for a candidate against a job's requirements.",
    "input_schema": {
        "type": "object",
        "properties": {
            "ats_score": {
                "type": "integer",
                "minimum": 0,
                "maximum": 100,
                "description": "Applicant Tracking System style compatibility/fit score, 0-100.",
            },
            "strengths": {"type": "array", "items": {"type": "string"}},
            "missing_skills": {"type": "array", "items": {"type": "string"}},
            "experience_gaps": {"type": "array", "items": {"type": "string"}},
            "recommendation": {
                "type": "string",
                "enum": [
                    "Strongly Recommended",
                    "Recommended",
                    "Consider with Reservations",
                    "Not Recommended",
                ],
            },
            "summary": {"type": "string", "description": "A short 1-3 sentence summary of the candidate's fit."},
        },
        "required": [
            "ats_score",
            "strengths",
            "missing_skills",
            "experience_gaps",
            "recommendation",
            "summary",
        ],
    },
}


class LLMExtractionError(Exception):
    """Raised when the LLM fails to produce a valid structured extraction."""


class EmbeddingError(Exception):
    """Raised when text embeddings cannot be generated."""


class ChatError(Exception):
    """Raised when the LLM fails to produce a chat answer."""


_CHAT_SYSTEM_PROMPT = (
    "You are a recruiting assistant helping a recruiter understand candidate-job matches. "
    "Answer the recruiter's question using ONLY the job description, candidate data, and match "
    "analysis provided in the user's message. Do not use any outside knowledge about the company, "
    "role, or candidates, and do not speculate beyond what the provided data supports. If the "
    "provided information is insufficient to answer, say so explicitly rather than guessing."
)


class LLMService:
    def __init__(self) -> None:
        self._client = anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
        self._openai_client = openai.AsyncOpenAI(api_key=settings.OPENAI_API_KEY) if settings.OPENAI_API_KEY else None

    async def extract_job_requirements(self, description: str) -> ExtractedRequirements:
        return await self._extract(
            schema=ExtractedRequirements,
            tool=_JOB_EXTRACTION_TOOL,
            tool_name=_JOB_EXTRACTION_TOOL_NAME,
            prompt=f"Extract structured hiring requirements from the following job description:\n\n{description}",
            error_context="job description",
        )

    async def extract_candidate_data(self, resume_text: str) -> CandidateExtracted:
        return await self._extract(
            schema=CandidateExtracted,
            tool=_CANDIDATE_EXTRACTION_TOOL,
            tool_name=_CANDIDATE_EXTRACTION_TOOL_NAME,
            prompt=f"Extract structured candidate information from the following resume/CV text:\n\n{resume_text}",
            error_context="resume",
        )

    async def analyze_candidate(
        self,
        job_requirements: dict,
        candidate_profile: dict,
        match_score: float,
    ) -> CandidateAnalysis:
        prompt = (
            "You are a recruiting assistant evaluating a candidate for a job opening. "
            "Given the job requirements, the candidate's profile, and a computed matching score "
            "(0-100, derived from semantic similarity, skill overlap, and experience match), "
            "produce a structured hiring analysis: an ATS-style score, the candidate's key "
            "strengths relevant to the role, any missing required skills, any experience gaps, "
            "a hiring recommendation, and a short summary.\n\n"
            f"Job requirements:\n{json.dumps(job_requirements, indent=2)}\n\n"
            f"Candidate profile:\n{json.dumps(candidate_profile, indent=2)}\n\n"
            f"Computed matching score: {match_score}"
        )
        return await self._extract(
            schema=CandidateAnalysis,
            tool=_CANDIDATE_ANALYSIS_TOOL,
            tool_name=_CANDIDATE_ANALYSIS_TOOL_NAME,
            prompt=prompt,
            error_context="candidate analysis",
        )

    async def answer_chat_question(self, context: str, question: str) -> str:
        try:
            response = await self._client.messages.create(
                model=settings.ANTHROPIC_MODEL,
                max_tokens=1024,
                system=_CHAT_SYSTEM_PROMPT,
                messages=[{"role": "user", "content": f"{context}\n\n---\n\nRecruiter question: {question}"}],
            )
        except anthropic.APIError as exc:
            logger.error("Anthropic API error during chat: %s", exc)
            raise ChatError("The LLM provider returned an error while answering the question.") from exc
        except Exception as exc:
            logger.exception("Unexpected error calling the LLM for chat")
            raise ChatError("Unexpected error while answering the question.") from exc

        text_block = next((block for block in response.content if block.type == "text"), None)
        if text_block is None or not text_block.text.strip():
            raise ChatError("The LLM did not return an answer.")

        return text_block.text.strip()

    async def get_embeddings(self, texts: list[str]) -> list[list[float]]:
        if self._openai_client is None:
            raise EmbeddingError("Embedding provider is not configured (missing OPENAI_API_KEY).")

        try:
            response = await self._openai_client.embeddings.create(
                model=settings.OPENAI_EMBEDDING_MODEL,
                input=texts,
            )
        except openai.APIError as exc:
            logger.error("OpenAI API error while generating embeddings: %s", exc)
            raise EmbeddingError("The embedding provider returned an error.") from exc
        except Exception as exc:
            logger.exception("Unexpected error calling the embedding provider")
            raise EmbeddingError("Unexpected error while generating embeddings.") from exc

        return [item.embedding for item in response.data]

    async def _extract(
        self,
        *,
        schema: type[ModelT],
        tool: dict,
        tool_name: str,
        prompt: str,
        error_context: str,
    ) -> ModelT:
        try:
            response = await self._client.messages.create(
                model=settings.ANTHROPIC_MODEL,
                max_tokens=1024,
                tools=[tool],
                tool_choice={"type": "tool", "name": tool_name},
                messages=[{"role": "user", "content": prompt}],
            )
        except anthropic.APIError as exc:
            logger.error("Anthropic API error during %s extraction: %s", error_context, exc)
            raise LLMExtractionError(
                f"The LLM provider returned an error while analyzing the {error_context}."
            ) from exc
        except Exception as exc:
            logger.exception("Unexpected error calling the LLM for %s extraction", error_context)
            raise LLMExtractionError(f"Unexpected error while analyzing the {error_context}.") from exc

        tool_use_block = next((block for block in response.content if block.type == "tool_use"), None)
        if tool_use_block is None:
            raise LLMExtractionError(f"The LLM did not return a structured extraction for the {error_context}.")

        try:
            return schema.model_validate(tool_use_block.input)
        except ValidationError as exc:
            logger.error("LLM returned an extraction that failed schema validation: %s", exc)
            raise LLMExtractionError(f"The LLM returned an invalid extraction for the {error_context}.") from exc


llm_service = LLMService()
