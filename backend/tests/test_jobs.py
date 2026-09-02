import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import UserRole
from app.schemas.job import GeneratedJobPosting
from app.services.auth_service import create_user
from app.services.llm_service import llm_service

STRUCTURED_JOB_PAYLOAD = {
    "title": "Backend Developer",
    "description": "We are hiring a backend developer to join our platform team.",
    "responsibilities": ["Design APIs", "Own backend services"],
    "required_skills": ["Python", "FastAPI", "PostgreSQL"],
    "preferred_skills": ["Docker"],
    "required_experience": "2+ years",
    "education_requirement": "Bachelor's degree preferred",
    "location": "Remote",
    "work_type": "remote",
    "screening_questions": ["How many years of Python experience do you have?"],
}


async def _create_hr(db_session: AsyncSession, email: str, password: str = "password123") -> None:
    await create_user(db_session, email=email, password=password, full_name="HR Person", role=UserRole.HR)


async def _create_candidate(db_session: AsyncSession, email: str, password: str = "password123") -> None:
    await create_user(db_session, email=email, password=password, full_name="Candidate Person", role=UserRole.CANDIDATE)


async def _login(client: AsyncClient, email: str, password: str = "password123") -> str:
    response = await client.post("/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def _create_job(client: AsyncClient, token: str, **overrides) -> dict:
    payload = {**STRUCTURED_JOB_PAYLOAD, **overrides}
    response = await client.post("/jobs", json=payload, headers=_auth(token))
    assert response.status_code == 201, response.text
    return response.json()


async def test_hr_can_create_job_as_draft(client: AsyncClient, db_session: AsyncSession) -> None:
    await _create_hr(db_session, "hr-create@example.com")
    token = await _login(client, "hr-create@example.com")

    body = await _create_job(client, token)
    job_id = body["job_id"]

    detail = await client.get(f"/jobs/{job_id}", headers=_auth(token))
    assert detail.status_code == 200, detail.text
    job = detail.json()
    assert job["status"] == "draft"
    assert job["title"] == STRUCTURED_JOB_PAYLOAD["title"]
    assert job["required_skills"] == STRUCTURED_JOB_PAYLOAD["required_skills"]
    assert job["hr_id"] is not None


async def test_candidate_cannot_create_job(client: AsyncClient, db_session: AsyncSession) -> None:
    await _create_candidate(db_session, "cand-create-job@example.com")
    token = await _login(client, "cand-create-job@example.com")

    response = await client.post("/jobs", json=STRUCTURED_JOB_PAYLOAD, headers=_auth(token))
    assert response.status_code == 403


async def test_candidate_cannot_edit_publish_or_delete_job(client: AsyncClient, db_session: AsyncSession) -> None:
    await _create_hr(db_session, "hr-owner1@example.com")
    hr_token = await _login(client, "hr-owner1@example.com")
    job_id = (await _create_job(client, hr_token))["job_id"]

    await _create_candidate(db_session, "cand-manage@example.com")
    cand_token = await _login(client, "cand-manage@example.com")

    assert (await client.patch(f"/jobs/{job_id}", json={"title": "Hacked"}, headers=_auth(cand_token))).status_code == 403
    assert (await client.post(f"/jobs/{job_id}/publish", headers=_auth(cand_token))).status_code == 403
    assert (await client.delete(f"/jobs/{job_id}", headers=_auth(cand_token))).status_code == 403


async def test_draft_job_not_visible_to_candidates(client: AsyncClient, db_session: AsyncSession) -> None:
    await _create_hr(db_session, "hr-draft@example.com")
    hr_token = await _login(client, "hr-draft@example.com")
    job_id = (await _create_job(client, hr_token))["job_id"]

    await _create_candidate(db_session, "cand-draft@example.com")
    cand_token = await _login(client, "cand-draft@example.com")

    detail = await client.get(f"/jobs/{job_id}", headers=_auth(cand_token))
    assert detail.status_code == 404

    listing = await client.get("/jobs", headers=_auth(cand_token))
    assert listing.status_code == 200
    assert all(job["id"] != job_id for job in listing.json())


async def test_published_job_visible_to_candidates(client: AsyncClient, db_session: AsyncSession) -> None:
    await _create_hr(db_session, "hr-pub@example.com")
    hr_token = await _login(client, "hr-pub@example.com")
    job_id = (await _create_job(client, hr_token))["job_id"]

    publish = await client.post(f"/jobs/{job_id}/publish", headers=_auth(hr_token))
    assert publish.status_code == 200, publish.text
    assert publish.json()["status"] == "published"

    await _create_candidate(db_session, "cand-pub@example.com")
    cand_token = await _login(client, "cand-pub@example.com")

    detail = await client.get(f"/jobs/{job_id}", headers=_auth(cand_token))
    assert detail.status_code == 200
    assert detail.json()["status"] == "published"

    listing = await client.get("/jobs", headers=_auth(cand_token))
    assert listing.status_code == 200
    assert any(job["id"] == job_id for job in listing.json())


async def test_unpublish_hides_job_from_candidates_again(client: AsyncClient, db_session: AsyncSession) -> None:
    await _create_hr(db_session, "hr-unpub@example.com")
    hr_token = await _login(client, "hr-unpub@example.com")
    job_id = (await _create_job(client, hr_token))["job_id"]

    await client.post(f"/jobs/{job_id}/publish", headers=_auth(hr_token))
    unpub = await client.post(f"/jobs/{job_id}/unpublish", headers=_auth(hr_token))
    assert unpub.status_code == 200
    assert unpub.json()["status"] == "draft"

    await _create_candidate(db_session, "cand-unpub@example.com")
    cand_token = await _login(client, "cand-unpub@example.com")
    detail = await client.get(f"/jobs/{job_id}", headers=_auth(cand_token))
    assert detail.status_code == 404


async def test_hr_can_edit_job_before_publishing(client: AsyncClient, db_session: AsyncSession) -> None:
    await _create_hr(db_session, "hr-edit@example.com")
    token = await _login(client, "hr-edit@example.com")
    job_id = (await _create_job(client, token))["job_id"]

    update = await client.patch(
        f"/jobs/{job_id}",
        json={"title": "Senior Backend Developer", "required_skills": ["Python", "FastAPI", "PostgreSQL", "AWS"]},
        headers=_auth(token),
    )
    assert update.status_code == 200, update.text
    body = update.json()
    assert body["title"] == "Senior Backend Developer"
    assert body["required_skills"] == ["Python", "FastAPI", "PostgreSQL", "AWS"]
    assert body["status"] == "draft"


async def test_hr_cannot_manage_another_hrs_job(client: AsyncClient, db_session: AsyncSession) -> None:
    await _create_hr(db_session, "hr-owner2@example.com")
    owner_token = await _login(client, "hr-owner2@example.com")
    job_id = (await _create_job(client, owner_token))["job_id"]

    await _create_hr(db_session, "hr-outsider@example.com")
    outsider_token = await _login(client, "hr-outsider@example.com")

    assert (await client.patch(f"/jobs/{job_id}", json={"title": "Nope"}, headers=_auth(outsider_token))).status_code == 404
    assert (await client.post(f"/jobs/{job_id}/publish", headers=_auth(outsider_token))).status_code == 404
    assert (await client.delete(f"/jobs/{job_id}", headers=_auth(outsider_token))).status_code == 404


async def test_hr_list_only_shows_own_jobs(client: AsyncClient, db_session: AsyncSession) -> None:
    await _create_hr(db_session, "hr-mine@example.com")
    mine_token = await _login(client, "hr-mine@example.com")
    mine_job_id = (await _create_job(client, mine_token, title="My Job"))["job_id"]

    await _create_hr(db_session, "hr-other@example.com")
    other_token = await _login(client, "hr-other@example.com")
    other_job_id = (await _create_job(client, other_token, title="Other Job"))["job_id"]

    listing = await client.get("/jobs", headers=_auth(mine_token))
    ids = [job["id"] for job in listing.json()]
    assert mine_job_id in ids
    assert other_job_id not in ids


async def test_delete_blocked_while_published_then_allowed_after_unpublish(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await _create_hr(db_session, "hr-delete@example.com")
    token = await _login(client, "hr-delete@example.com")
    job_id = (await _create_job(client, token))["job_id"]

    await client.post(f"/jobs/{job_id}/publish", headers=_auth(token))
    blocked = await client.delete(f"/jobs/{job_id}", headers=_auth(token))
    assert blocked.status_code == 409

    await client.post(f"/jobs/{job_id}/unpublish", headers=_auth(token))
    allowed = await client.delete(f"/jobs/{job_id}", headers=_auth(token))
    assert allowed.status_code == 204

    detail = await client.get(f"/jobs/{job_id}", headers=_auth(token))
    assert detail.status_code == 404


async def test_ai_generation_returns_valid_structured_draft(
    client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fake_generate(prompt: str) -> GeneratedJobPosting:
        assert "Python" in prompt
        return GeneratedJobPosting(
            title="Backend Developer",
            description="We are looking for a backend developer with strong API experience.",
            responsibilities=["Build and maintain REST APIs", "Collaborate with the product team"],
            required_skills=["Python", "FastAPI", "PostgreSQL"],
            preferred_skills=["Docker", "AWS"],
            required_experience="2+ years",
            education_requirement="Bachelor's degree in Computer Science or equivalent experience",
            screening_questions=[
                "How many years of experience do you have with FastAPI?",
                "Have you worked with PostgreSQL in production?",
            ],
        )

    monkeypatch.setattr(llm_service, "generate_job_posting", fake_generate)

    await _create_hr(db_session, "hr-ai@example.com")
    token = await _login(client, "hr-ai@example.com")

    response = await client.post(
        "/jobs/generate",
        json={"prompt": "I need a backend developer with 2+ years of experience using Python, FastAPI and PostgreSQL."},
        headers=_auth(token),
    )
    assert response.status_code == 200, response.text
    draft = response.json()
    assert draft["title"] == "Backend Developer"
    assert "Python" in draft["required_skills"]
    assert len(draft["screening_questions"]) >= 1


async def test_candidate_cannot_use_ai_generation(client: AsyncClient, db_session: AsyncSession) -> None:
    await _create_candidate(db_session, "cand-ai@example.com")
    token = await _login(client, "cand-ai@example.com")

    response = await client.post("/jobs/generate", json={"prompt": "A backend developer role."}, headers=_auth(token))
    assert response.status_code == 403


async def test_hr_can_edit_ai_generated_draft_before_creating_job(
    client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fake_generate(prompt: str) -> GeneratedJobPosting:
        return GeneratedJobPosting(
            title="Backend Developer",
            description="Draft description.",
            responsibilities=["Build APIs"],
            required_skills=["Python"],
            preferred_skills=[],
            required_experience="2+ years",
            education_requirement="",
            screening_questions=["Tell us about your Python experience."],
        )

    monkeypatch.setattr(llm_service, "generate_job_posting", fake_generate)

    await _create_hr(db_session, "hr-ai-edit@example.com")
    token = await _login(client, "hr-ai-edit@example.com")

    generated = (
        await client.post("/jobs/generate", json={"prompt": "Backend developer role."}, headers=_auth(token))
    ).json()

    # The HR user edits the AI draft before persisting it -- required_skills gains an entry
    # and the description is rewritten -- exactly the "review and edit before publishing" flow.
    generated["required_skills"].append("FastAPI")
    generated["description"] = "Edited by HR: " + generated["description"]

    created = await client.post("/jobs", json=generated, headers=_auth(token))
    assert created.status_code == 201, created.text
    job_id = created.json()["job_id"]

    detail = (await client.get(f"/jobs/{job_id}", headers=_auth(token))).json()
    assert detail["status"] == "draft"
    assert detail["required_skills"] == ["Python", "FastAPI"]
    assert detail["description"].startswith("Edited by HR:")
