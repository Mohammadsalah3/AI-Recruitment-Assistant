"""The fake AI provider used by end-to-end tests is deterministic and guarded from production."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.services.fake_llm_service import FakeLLMService
from app.services.llm_service import EmbeddingError


async def test_fake_reads_key_value_cv() -> None:
    cv = "Name: Dana Ortiz\nTitle: Backend Engineer\nExperience: 7 years\nSkills: Python, FastAPI, Docker\n"
    data = await FakeLLMService().extract_candidate_data(cv)
    assert data.name == "Dana Ortiz"
    assert data.years_of_experience == "7 years"
    assert data.skills == ["Python", "FastAPI", "Docker"]


async def test_fake_reads_job_requirements() -> None:
    req = await FakeLLMService().extract_job_requirements("Required skills: Python, SQL\nExperience: 3 years")
    assert req.required_skills == ["Python", "SQL"]
    assert req.minimum_experience == "3 years"


async def test_fake_has_no_embeddings() -> None:
    with pytest.raises(EmbeddingError):
        await FakeLLMService().get_embeddings(["x"])


def test_fake_provider_refused_outside_development() -> None:
    with pytest.raises(ValidationError, match="LLM_PROVIDER=fake"):
        Settings(_env_file=None, ENVIRONMENT="production", SECRET_KEY="x" * 48, LLM_PROVIDER="fake")
    assert Settings(_env_file=None, ENVIRONMENT="test", LLM_PROVIDER="fake").LLM_PROVIDER == "fake"
