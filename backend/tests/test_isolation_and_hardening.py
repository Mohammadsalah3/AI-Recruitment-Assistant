"""Tenant isolation in the legacy match/analyze/results/chat pipeline, plus security hardening."""

import pytest
from httpx import AsyncClient
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import DEFAULT_SECRET_KEY, Settings, settings
from app.core.security import create_access_token
from app.models.user import UserRole
from app.schemas.candidate import CandidateExtracted
from app.services import auth_service, candidate_service
from app.services.auth_service import EmailAlreadyRegisteredError, create_user
from app.services.llm_service import EmbeddingError, llm_service

PDF_BYTES = b"%PDF-1.4 fake pdf bytes"

JOB_PAYLOAD = {
    "title": "Backend Developer",
    "description": "We are hiring a backend developer.",
    "required_skills": ["Python", "FastAPI"],
    "required_experience": "3 years",
}


async def _create_user(db_session: AsyncSession, email: str, role: UserRole, password: str = "password123") -> None:
    await create_user(db_session, email=email, password=password, full_name="Some Person", role=role)


async def _login(client: AsyncClient, email: str, password: str = "password123") -> str:
    response = await client.post("/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _patch_ai(monkeypatch: pytest.MonkeyPatch) -> None:
    """Resume extraction returns a name derived from the file content; embeddings are unavailable
    so matching uses the deterministic token-overlap fallback (no network calls)."""

    def fake_extract_text(file_bytes: bytes) -> str:
        return file_bytes.decode("latin-1")

    async def fake_extract_candidate_data(resume_text: str) -> CandidateExtracted:
        name = resume_text.split("NAME:", 1)[1].strip() if "NAME:" in resume_text else "Unnamed"
        return CandidateExtracted(name=name, skills=["Python", "FastAPI"], years_of_experience="4 years")

    async def no_embeddings(texts: list[str]) -> list[list[float]]:
        raise EmbeddingError("disabled in tests")

    monkeypatch.setattr(candidate_service, "extract_text", fake_extract_text)
    monkeypatch.setattr(llm_service, "extract_candidate_data", fake_extract_candidate_data)
    monkeypatch.setattr(llm_service, "get_embeddings", no_embeddings)


async def _bulk_upload(client: AsyncClient, token: str, *names: str) -> None:
    files = [("files", (f"{n}.pdf", PDF_BYTES + f" NAME:{n}".encode(), "application/pdf")) for n in names]
    response = await client.post("/candidates/upload", files=files, headers=_auth(token))
    assert response.status_code == 200, response.text
    assert all(r["status"] == "success" for r in response.json()["results"]), response.text


async def _create_job(client: AsyncClient, token: str) -> int:
    response = await client.post("/jobs", json=JOB_PAYLOAD, headers=_auth(token))
    assert response.status_code == 201, response.text
    return response.json()["job_id"]


# --- Tenant isolation in the legacy pipeline ---------------------------------------------


async def test_match_only_ranks_candidates_uploaded_by_job_owner(
    client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    _patch_ai(monkeypatch)
    await _create_user(db_session, "hr-a-iso@example.com", UserRole.HR)
    await _create_user(db_session, "hr-b-iso@example.com", UserRole.HR)
    await _create_user(db_session, "cand-iso@example.com", UserRole.CANDIDATE)
    token_a = await _login(client, "hr-a-iso@example.com")
    token_b = await _login(client, "hr-b-iso@example.com")
    token_cand = await _login(client, "cand-iso@example.com")

    await _bulk_upload(client, token_a, "AliceFromA", "AaronFromA")
    await _bulk_upload(client, token_b, "BobFromB")
    # A candidate's self-service profile must never enter an HR user's bulk matching.
    resume = await client.post(
        "/candidates/me/resume",
        files={"file": ("me.pdf", PDF_BYTES + b" NAME:SelfServiceCandidate", "application/pdf")},
        headers=_auth(token_cand),
    )
    assert resume.status_code == 200, resume.text

    job_id = await _create_job(client, token_a)
    response = await client.post(f"/jobs/{job_id}/match", headers=_auth(token_a))
    assert response.status_code == 200, response.text
    names = sorted(r["candidate_name"] for r in response.json()["results"])
    assert names == ["AaronFromA", "AliceFromA"]
    assert response.json()["total_candidates_considered"] == 2


async def test_hr_cannot_use_legacy_endpoints_on_another_hrs_job(
    client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    _patch_ai(monkeypatch)
    await _create_user(db_session, "hr-owner-iso@example.com", UserRole.HR)
    await _create_user(db_session, "hr-intruder-iso@example.com", UserRole.HR)
    owner = await _login(client, "hr-owner-iso@example.com")
    intruder = await _login(client, "hr-intruder-iso@example.com")

    await _bulk_upload(client, owner, "OwnersCandidate")
    job_id = await _create_job(client, owner)
    assert (await client.post(f"/jobs/{job_id}/match", headers=_auth(owner))).status_code == 200

    attempts = [
        client.post(f"/jobs/{job_id}/match", headers=_auth(intruder)),
        client.post(f"/jobs/{job_id}/analyze", headers=_auth(intruder)),
        client.post("/analyze", json={"job_id": job_id, "top_k": 1}, headers=_auth(intruder)),
        client.get(f"/results/{job_id}", headers=_auth(intruder)),
        client.post("/chat", json={"job_id": job_id, "question": "Who is best?"}, headers=_auth(intruder)),
    ]
    for attempt in attempts:
        response = await attempt
        assert response.status_code == 404, (response.request.url, response.text)

    # The owner still sees their own results.
    own = await client.get(f"/results/{job_id}", headers=_auth(owner))
    assert own.status_code == 200
    assert [c["name"] for c in own.json()["candidates"]] == ["OwnersCandidate"]


# --- Upload hardening --------------------------------------------------------------------


async def test_upload_rejects_non_pdf_bytes_even_with_pdf_name_and_type(
    client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    _patch_ai(monkeypatch)
    await _create_user(db_session, "cand-magic@example.com", UserRole.CANDIDATE)
    token = await _login(client, "cand-magic@example.com")

    response = await client.post(
        "/candidates/me/resume",
        files={"file": ("resume.pdf", b"<html><script>alert(1)</script></html>", "application/pdf")},
        headers=_auth(token),
    )
    assert response.status_code == 400
    assert "PDF" in response.json()["detail"]


async def test_upload_rejects_oversized_file(
    client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    _patch_ai(monkeypatch)
    await _create_user(db_session, "cand-big@example.com", UserRole.CANDIDATE)
    token = await _login(client, "cand-big@example.com")

    big = PDF_BYTES + b"0" * candidate_service.MAX_RESUME_SIZE_BYTES
    response = await client.post(
        "/candidates/me/resume", files={"file": ("big.pdf", big, "application/pdf")}, headers=_auth(token)
    )
    assert response.status_code == 400
    assert "5MB" in response.json()["detail"]


async def test_bulk_upload_caps_file_count(
    client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    _patch_ai(monkeypatch)
    await _create_user(db_session, "hr-many@example.com", UserRole.HR)
    token = await _login(client, "hr-many@example.com")

    files = [
        ("files", (f"{i}.pdf", PDF_BYTES, "application/pdf"))
        for i in range(candidate_service.MAX_FILES_PER_BULK_UPLOAD + 1)
    ]
    response = await client.post("/candidates/upload", files=files, headers=_auth(token))
    assert response.status_code == 400


async def test_resume_download_is_always_pdf_with_safe_filename(
    client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    _patch_ai(monkeypatch)
    await _create_user(db_session, "cand-dl@example.com", UserRole.CANDIDATE)
    token = await _login(client, "cand-dl@example.com")

    # Client claims text/html and uses a filename with quotes/semicolons.
    upload = await client.post(
        "/candidates/me/resume",
        files={"file": ('my"cv;x=1.pdf', PDF_BYTES, "text/html")},
        headers=_auth(token),
    )
    assert upload.status_code == 200, upload.text

    response = await client.get("/candidates/me/resume", headers=_auth(token))
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["x-content-type-options"] == "nosniff"
    disposition = response.headers["content-disposition"]
    # (httpx percent-encodes quotes in multipart filenames, so the exact stored name varies.)
    plain_value = disposition.split('filename="', 1)[1].split('"', 1)[0]
    assert ";" not in plain_value and "=" not in plain_value
    assert "filename*=UTF-8''" in disposition


def test_content_disposition_cannot_be_broken_out_of() -> None:
    from app.api.files import _content_disposition

    header = _content_disposition('evil".html"\r\nSet-Cookie: session=1;.pdf')
    assert "\r" not in header and "\n" not in header
    plain, encoded = header.split("; filename*=UTF-8''")
    assert plain == 'inline; filename="evil_.html___Set-Cookie_ session_1_.pdf"'
    assert '"' not in encoded and ";" not in encoded
    assert _content_disposition(None) == "inline; filename=\"resume.pdf\"; filename*=UTF-8''resume.pdf"


# --- Auth hardening ----------------------------------------------------------------------


async def test_token_subject_is_user_id_and_email_subject_is_rejected(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await _create_user(db_session, "cand-sub@example.com", UserRole.CANDIDATE)
    token = await _login(client, "cand-sub@example.com")
    me = await client.get("/auth/me", headers=_auth(token))
    assert me.status_code == 200

    from app.core.security import decode_access_token

    assert decode_access_token(token)["sub"] == str(me.json()["id"])

    email_token = create_access_token(subject="cand-sub@example.com")
    response = await client.get("/auth/me", headers=_auth(email_token))
    assert response.status_code == 401


async def test_login_is_rate_limited(client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "RATE_LIMIT_ENABLED", True)
    await _create_user(db_session, "cand-rl@example.com", UserRole.CANDIDATE)

    from app.api.rate_limit import LOGIN_LIMIT

    for _ in range(LOGIN_LIMIT.limit):
        response = await client.post("/auth/login", json={"email": "cand-rl@example.com", "password": "wrong-pass"})
        assert response.status_code == 401

    response = await client.post("/auth/login", json={"email": "cand-rl@example.com", "password": "password123"})
    assert response.status_code == 429
    assert int(response.headers["retry-after"]) >= 1


async def test_concurrent_duplicate_registration_is_a_clean_conflict(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    await _create_user(db_session, "dup-race@example.com", UserRole.CANDIDATE)

    # Simulate the race: the pre-insert lookup misses, so only the unique index catches it.
    async def lookup_misses(db, email):
        return None

    monkeypatch.setattr(auth_service, "get_user_by_email", lookup_misses)
    with pytest.raises(EmailAlreadyRegisteredError):
        await _create_user(db_session, "dup-race@example.com", UserRole.CANDIDATE)


def test_default_secret_key_refused_outside_development() -> None:
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        Settings(_env_file=None, ENVIRONMENT="production", SECRET_KEY=DEFAULT_SECRET_KEY)
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        Settings(_env_file=None, ENVIRONMENT="production", SECRET_KEY="too-short")

    assert Settings(_env_file=None, ENVIRONMENT="production", SECRET_KEY="x" * 48).ENVIRONMENT == "production"
    assert Settings(_env_file=None, ENVIRONMENT="development", SECRET_KEY=DEFAULT_SECRET_KEY)
