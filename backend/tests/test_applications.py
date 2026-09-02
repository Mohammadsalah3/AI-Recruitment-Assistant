import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import UserRole
from app.schemas.candidate import CandidateExtracted
from app.services import candidate_service
from app.services.auth_service import create_user
from app.services.llm_service import llm_service

STRUCTURED_JOB_PAYLOAD = {
    "title": "Backend Developer",
    "description": "We are hiring a backend developer to join our platform team.",
    "required_skills": ["Python"],
}


async def _create_hr(db_session: AsyncSession, email: str, password: str = "password123") -> None:
    await create_user(db_session, email=email, password=password, full_name="HR Person", role=UserRole.HR)


async def _create_candidate(db_session: AsyncSession, email: str, full_name: str = "Candidate Person", password: str = "password123") -> None:
    await create_user(db_session, email=email, password=password, full_name=full_name, role=UserRole.CANDIDATE)


async def _login(client: AsyncClient, email: str, password: str = "password123") -> str:
    response = await client.post("/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def _create_and_publish_job(client: AsyncClient, hr_token: str, **overrides) -> int:
    payload = {**STRUCTURED_JOB_PAYLOAD, **overrides}
    created = await client.post("/jobs", json=payload, headers=_auth(hr_token))
    assert created.status_code == 201, created.text
    job_id = created.json()["job_id"]
    published = await client.post(f"/jobs/{job_id}/publish", headers=_auth(hr_token))
    assert published.status_code == 200, published.text
    return job_id


def _patch_resume_pipeline(monkeypatch: pytest.MonkeyPatch, name: str = "Candidate Person") -> None:
    def fake_extract_text(file_bytes: bytes) -> str:
        return "resume text"

    async def fake_extract_candidate_data(resume_text: str) -> CandidateExtracted:
        return CandidateExtracted(name=name, email="candidate@example.com")

    monkeypatch.setattr(candidate_service, "extract_text", fake_extract_text)
    monkeypatch.setattr(llm_service, "extract_candidate_data", fake_extract_candidate_data)


async def _give_candidate_a_resume(client: AsyncClient, token: str) -> None:
    response = await client.post(
        "/candidates/me/resume",
        files={"file": ("resume.pdf", b"%PDF-1.4 fake pdf bytes", "application/pdf")},
        headers=_auth(token),
    )
    assert response.status_code == 200, response.text


async def test_candidate_can_apply_to_published_job(
    client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    await _create_hr(db_session, "hr-apply@example.com")
    hr_token = await _login(client, "hr-apply@example.com")
    job_id = await _create_and_publish_job(client, hr_token)

    _patch_resume_pipeline(monkeypatch)
    await _create_candidate(db_session, "cand-apply@example.com")
    cand_token = await _login(client, "cand-apply@example.com")
    await _give_candidate_a_resume(client, cand_token)

    response = await client.post("/applications", json={"job_id": job_id}, headers=_auth(cand_token))
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["job_id"] == job_id
    assert body["status"] == "applied"
    assert body["job_title"] == STRUCTURED_JOB_PAYLOAD["title"]


async def test_cannot_apply_without_resume(client: AsyncClient, db_session: AsyncSession) -> None:
    await _create_hr(db_session, "hr-noresume@example.com")
    hr_token = await _login(client, "hr-noresume@example.com")
    job_id = await _create_and_publish_job(client, hr_token)

    await _create_candidate(db_session, "cand-noresume@example.com")
    cand_token = await _login(client, "cand-noresume@example.com")

    response = await client.post("/applications", json={"job_id": job_id}, headers=_auth(cand_token))
    assert response.status_code == 400


async def test_cannot_apply_to_draft_job(client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch) -> None:
    await _create_hr(db_session, "hr-draftjob@example.com")
    hr_token = await _login(client, "hr-draftjob@example.com")
    created = await client.post("/jobs", json=STRUCTURED_JOB_PAYLOAD, headers=_auth(hr_token))
    job_id = created.json()["job_id"]

    _patch_resume_pipeline(monkeypatch)
    await _create_candidate(db_session, "cand-draftjob@example.com")
    cand_token = await _login(client, "cand-draftjob@example.com")
    await _give_candidate_a_resume(client, cand_token)

    response = await client.post("/applications", json={"job_id": job_id}, headers=_auth(cand_token))
    assert response.status_code == 404


async def test_duplicate_application_rejected(
    client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    await _create_hr(db_session, "hr-dup@example.com")
    hr_token = await _login(client, "hr-dup@example.com")
    job_id = await _create_and_publish_job(client, hr_token)

    _patch_resume_pipeline(monkeypatch)
    await _create_candidate(db_session, "cand-dup@example.com")
    cand_token = await _login(client, "cand-dup@example.com")
    await _give_candidate_a_resume(client, cand_token)

    first = await client.post("/applications", json={"job_id": job_id}, headers=_auth(cand_token))
    assert first.status_code == 201

    second = await client.post("/applications", json={"job_id": job_id}, headers=_auth(cand_token))
    assert second.status_code == 409


async def test_candidate_sees_only_own_applications(
    client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    await _create_hr(db_session, "hr-isolate@example.com")
    hr_token = await _login(client, "hr-isolate@example.com")
    job_id = await _create_and_publish_job(client, hr_token)

    _patch_resume_pipeline(monkeypatch, name="Candidate A")
    await _create_candidate(db_session, "cand-a@example.com", full_name="Candidate A")
    token_a = await _login(client, "cand-a@example.com")
    await _give_candidate_a_resume(client, token_a)
    apply_a = await client.post("/applications", json={"job_id": job_id}, headers=_auth(token_a))
    assert apply_a.status_code == 201
    application_a_id = apply_a.json()["id"]

    _patch_resume_pipeline(monkeypatch, name="Candidate B")
    await _create_candidate(db_session, "cand-b@example.com", full_name="Candidate B")
    token_b = await _login(client, "cand-b@example.com")
    await _give_candidate_a_resume(client, token_b)

    listing_b = await client.get("/applications/me", headers=_auth(token_b))
    assert listing_b.status_code == 200
    assert listing_b.json() == []

    listing_a = await client.get("/applications/me", headers=_auth(token_a))
    assert listing_a.status_code == 200
    assert [a["id"] for a in listing_a.json()] == [application_a_id]

    # Candidate B cannot download candidate A's resume via the application.
    resume_response = await client.get(f"/applications/{application_a_id}/resume", headers=_auth(token_b))
    assert resume_response.status_code == 404


async def test_hr_sees_only_applications_for_own_jobs(
    client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    await _create_hr(db_session, "hr-owner@example.com")
    owner_token = await _login(client, "hr-owner@example.com")
    job_id = await _create_and_publish_job(client, owner_token)

    _patch_resume_pipeline(monkeypatch)
    await _create_candidate(db_session, "cand-forowner@example.com")
    cand_token = await _login(client, "cand-forowner@example.com")
    await _give_candidate_a_resume(client, cand_token)
    apply_response = await client.post("/applications", json={"job_id": job_id}, headers=_auth(cand_token))
    assert apply_response.status_code == 201

    await _create_hr(db_session, "hr-outsider@example.com")
    outsider_token = await _login(client, "hr-outsider@example.com")

    outsider_listing = await client.get(f"/jobs/{job_id}/applications", headers=_auth(outsider_token))
    assert outsider_listing.status_code == 404

    owner_listing = await client.get(f"/jobs/{job_id}/applications", headers=_auth(owner_token))
    assert owner_listing.status_code == 200
    assert len(owner_listing.json()) == 1
    assert owner_listing.json()[0]["candidate_name"] == "Candidate Person"


async def test_candidate_cannot_list_job_applications(client: AsyncClient, db_session: AsyncSession) -> None:
    await _create_hr(db_session, "hr-forbidden@example.com")
    hr_token = await _login(client, "hr-forbidden@example.com")
    job_id = await _create_and_publish_job(client, hr_token)

    await _create_candidate(db_session, "cand-forbidden@example.com")
    cand_token = await _login(client, "cand-forbidden@example.com")

    response = await client.get(f"/jobs/{job_id}/applications", headers=_auth(cand_token))
    assert response.status_code == 403


async def test_hr_can_update_application_status_for_own_job(
    client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    await _create_hr(db_session, "hr-status@example.com")
    hr_token = await _login(client, "hr-status@example.com")
    job_id = await _create_and_publish_job(client, hr_token)

    _patch_resume_pipeline(monkeypatch)
    await _create_candidate(db_session, "cand-status@example.com")
    cand_token = await _login(client, "cand-status@example.com")
    await _give_candidate_a_resume(client, cand_token)
    apply_response = await client.post("/applications", json={"job_id": job_id}, headers=_auth(cand_token))
    application_id = apply_response.json()["id"]

    update = await client.patch(
        f"/applications/{application_id}/status", json={"status": "shortlisted"}, headers=_auth(hr_token)
    )
    assert update.status_code == 200, update.text
    assert update.json()["status"] == "shortlisted"

    mine = await client.get("/applications/me", headers=_auth(cand_token))
    assert mine.json()[0]["status"] == "shortlisted"


async def test_hr_cannot_update_status_for_another_hrs_job_application(
    client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    await _create_hr(db_session, "hr-status-owner@example.com")
    owner_token = await _login(client, "hr-status-owner@example.com")
    job_id = await _create_and_publish_job(client, owner_token)

    _patch_resume_pipeline(monkeypatch)
    await _create_candidate(db_session, "cand-status-outsider@example.com")
    cand_token = await _login(client, "cand-status-outsider@example.com")
    await _give_candidate_a_resume(client, cand_token)
    apply_response = await client.post("/applications", json={"job_id": job_id}, headers=_auth(cand_token))
    application_id = apply_response.json()["id"]

    await _create_hr(db_session, "hr-status-outsider@example.com")
    outsider_token = await _login(client, "hr-status-outsider@example.com")

    response = await client.patch(
        f"/applications/{application_id}/status", json={"status": "rejected"}, headers=_auth(outsider_token)
    )
    assert response.status_code == 404


async def test_candidate_can_download_own_application_resume(
    client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    await _create_hr(db_session, "hr-selfresume@example.com")
    hr_token = await _login(client, "hr-selfresume@example.com")
    job_id = await _create_and_publish_job(client, hr_token)

    _patch_resume_pipeline(monkeypatch)
    await _create_candidate(db_session, "cand-selfresume@example.com")
    cand_token = await _login(client, "cand-selfresume@example.com")
    await _give_candidate_a_resume(client, cand_token)
    apply_response = await client.post("/applications", json={"job_id": job_id}, headers=_auth(cand_token))
    application_id = apply_response.json()["id"]

    response = await client.get(f"/applications/{application_id}/resume", headers=_auth(cand_token))
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"

    hr_response = await client.get(f"/applications/{application_id}/resume", headers=_auth(hr_token))
    assert hr_response.status_code == 200
