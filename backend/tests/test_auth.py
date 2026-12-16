from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import UserRole
from app.services.auth_service import create_user


async def _register_candidate(client: AsyncClient, email: str, password: str = "password123") -> dict:
    response = await client.post(
        "/auth/register",
        json={"email": email, "password": password, "full_name": "Test User"},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def _create_hr_user(db_session: AsyncSession, email: str, password: str = "password123") -> None:
    await create_user(db_session, email=email, password=password, full_name="HR Person", role=UserRole.HR)


async def _login(client: AsyncClient, email: str, password: str = "password123") -> str:
    response = await client.post("/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


async def test_register_creates_candidate_user(client: AsyncClient) -> None:
    body = await _register_candidate(client, "cand1@example.com")
    assert body["email"] == "cand1@example.com"
    assert body["role"] == "candidate"
    assert "hashed_password" not in body


async def test_register_cannot_self_grant_hr_role(client: AsyncClient) -> None:
    # The public endpoint has no `role` field at all; any role sent in the body is ignored,
    # and the account always comes out as `candidate`. HR accounts require the CLI script.
    response = await client.post(
        "/auth/register",
        json={"email": "sneaky@example.com", "password": "password123", "full_name": "Sneaky", "role": "hr"},
    )
    assert response.status_code == 201
    assert response.json()["role"] == "candidate"


async def test_register_duplicate_email_rejected(client: AsyncClient) -> None:
    await _register_candidate(client, "dupe@example.com")
    response = await client.post(
        "/auth/register",
        json={"email": "dupe@example.com", "password": "password123", "full_name": "Dupe"},
    )
    assert response.status_code == 409


async def test_create_user_service_can_create_hr_role(db_session: AsyncSession) -> None:
    user = await create_user(
        db_session, email="hr-direct@example.com", password="password123", full_name="Direct HR", role=UserRole.HR
    )
    assert user.role == UserRole.HR


async def test_login_success_returns_token_and_user(client: AsyncClient) -> None:
    await _register_candidate(client, "login-ok@example.com")
    response = await client.post("/auth/login", json={"email": "login-ok@example.com", "password": "password123"})
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["user"]["email"] == "login-ok@example.com"
    assert body["user"]["role"] == "candidate"


async def test_login_wrong_password_rejected(client: AsyncClient) -> None:
    await _register_candidate(client, "wrongpw@example.com")
    response = await client.post("/auth/login", json={"email": "wrongpw@example.com", "password": "nope12345"})
    assert response.status_code == 401


async def test_login_unknown_email_rejected(client: AsyncClient) -> None:
    response = await client.post("/auth/login", json={"email": "ghost@example.com", "password": "password123"})
    assert response.status_code == 401


async def test_unauthenticated_request_rejected(client: AsyncClient) -> None:
    response = await client.get("/jobs/1/screening-runs")
    assert response.status_code == 401


async def test_invalid_token_rejected(client: AsyncClient) -> None:
    response = await client.get("/jobs/1/screening-runs", headers={"Authorization": "Bearer not-a-real-token"})
    assert response.status_code == 401


async def test_me_returns_authenticated_candidate_user(client: AsyncClient) -> None:
    await _register_candidate(client, "me-cand@example.com")
    token = await _login(client, "me-cand@example.com")
    response = await client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    body = response.json()
    assert body["email"] == "me-cand@example.com"
    assert body["role"] == "candidate"


async def test_me_returns_authenticated_hr_user(client: AsyncClient, db_session: AsyncSession) -> None:
    await _create_hr_user(db_session, "me-hr@example.com")
    token = await _login(client, "me-hr@example.com")
    response = await client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    body = response.json()
    assert body["email"] == "me-hr@example.com"
    assert body["role"] == "hr"


async def test_hr_user_can_reach_hr_endpoint(client: AsyncClient, db_session: AsyncSession) -> None:
    await _create_hr_user(db_session, "hr-access@example.com")
    token = await _login(client, "hr-access@example.com")
    response = await client.get("/jobs/999999/screening-runs", headers={"Authorization": f"Bearer {token}"})
    # Authorization passes; the 404 comes from the business logic (job doesn't exist), not the auth layer.
    assert response.status_code == 404


async def test_candidate_user_rejected_from_hr_endpoint(client: AsyncClient) -> None:
    await _register_candidate(client, "cand-access@example.com")
    token = await _login(client, "cand-access@example.com")
    response = await client.get("/jobs/999999/screening-runs", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 403


async def test_candidate_user_rejected_from_job_creation(client: AsyncClient) -> None:
    await _register_candidate(client, "cand-jobs@example.com")
    token = await _login(client, "cand-jobs@example.com")
    response = await client.post(
        "/jobs",
        json={"title": "AI Engineer", "description": "Some job description."},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403
