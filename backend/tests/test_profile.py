import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import UserRole
from app.schemas.candidate import CandidateExtracted
from app.services import candidate_service
from app.services.auth_service import create_user
from app.services.llm_service import llm_service

FAKE_RESUME_TEXT = "Jane Doe\nSenior Engineer\njane@example.com"


async def _create_hr(db_session: AsyncSession, email: str, password: str = "password123") -> None:
    await create_user(db_session, email=email, password=password, full_name="HR Person", role=UserRole.HR)


async def _create_candidate(db_session: AsyncSession, email: str, full_name: str = "Jane Doe", password: str = "password123") -> None:
    await create_user(db_session, email=email, password=password, full_name=full_name, role=UserRole.CANDIDATE)


async def _login(client: AsyncClient, email: str, password: str = "password123") -> str:
    response = await client.post("/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _patch_resume_pipeline(monkeypatch: pytest.MonkeyPatch, name: str = "Jane Doe", email: str = "jane@example.com") -> None:
    def fake_extract_text(file_bytes: bytes) -> str:
        return FAKE_RESUME_TEXT

    async def fake_extract_candidate_data(resume_text: str) -> CandidateExtracted:
        return CandidateExtracted(name=name, email=email, current_title="Senior Engineer")

    monkeypatch.setattr(candidate_service, "extract_text", fake_extract_text)
    monkeypatch.setattr(llm_service, "extract_candidate_data", fake_extract_candidate_data)


async def _upload_resume(client: AsyncClient, token: str, filename: str = "resume.pdf"):
    return await client.post(
        "/candidates/me/resume",
        files={"file": (filename, b"%PDF-1.4 fake pdf bytes", "application/pdf")},
        headers=_auth(token),
    )


async def test_candidate_can_upload_resume_and_profile_is_created(
    client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    _patch_resume_pipeline(monkeypatch)
    await _create_candidate(db_session, "cand-upload@example.com")
    token = await _login(client, "cand-upload@example.com")

    response = await _upload_resume(client, token)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["name"] == "Jane Doe"
    assert body["has_resume"] is True
    assert body["resume_filename"] == "resume.pdf"

    profile = await client.get("/candidates/me", headers=_auth(token))
    assert profile.status_code == 200
    assert profile.json()["has_resume"] is True


async def test_profile_missing_before_resume_upload(client: AsyncClient, db_session: AsyncSession) -> None:
    await _create_candidate(db_session, "cand-noprofile@example.com")
    token = await _login(client, "cand-noprofile@example.com")

    response = await client.get("/candidates/me", headers=_auth(token))
    assert response.status_code == 404


async def test_non_pdf_resume_rejected(client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_resume_pipeline(monkeypatch)
    await _create_candidate(db_session, "cand-badfile@example.com")
    token = await _login(client, "cand-badfile@example.com")

    response = await client.post(
        "/candidates/me/resume",
        files={"file": ("resume.txt", b"not a pdf", "text/plain")},
        headers=_auth(token),
    )
    assert response.status_code == 400


async def test_hr_cannot_access_candidate_profile_endpoints(client: AsyncClient, db_session: AsyncSession) -> None:
    await _create_hr(db_session, "hr-profile@example.com")
    token = await _login(client, "hr-profile@example.com")

    assert (await client.get("/candidates/me", headers=_auth(token))).status_code == 403
    assert (await _upload_resume(client, token)).status_code == 403


async def test_reuploading_resume_replaces_existing_profile(
    client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    _patch_resume_pipeline(monkeypatch, name="Jane Doe")
    await _create_candidate(db_session, "cand-reupload@example.com")
    token = await _login(client, "cand-reupload@example.com")

    first = await _upload_resume(client, token, filename="v1.pdf")
    assert first.status_code == 200
    first_id = first.json()["id"]

    _patch_resume_pipeline(monkeypatch, name="Jane D. Updated")
    second = await _upload_resume(client, token, filename="v2.pdf")
    assert second.status_code == 200
    assert second.json()["id"] == first_id
    assert second.json()["name"] == "Jane D. Updated"
    assert second.json()["resume_filename"] == "v2.pdf"


async def test_candidate_can_download_own_resume(
    client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    _patch_resume_pipeline(monkeypatch)
    await _create_candidate(db_session, "cand-download@example.com")
    token = await _login(client, "cand-download@example.com")
    await _upload_resume(client, token)

    response = await client.get("/candidates/me/resume", headers=_auth(token))
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"


async def test_candidate_without_resume_cannot_download(client: AsyncClient, db_session: AsyncSession) -> None:
    await _create_candidate(db_session, "cand-nodownload@example.com")
    token = await _login(client, "cand-nodownload@example.com")

    response = await client.get("/candidates/me/resume", headers=_auth(token))
    assert response.status_code == 404
