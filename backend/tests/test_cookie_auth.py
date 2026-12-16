"""Cookie-based sessions: httpOnly cookies, CSRF guard, refresh rotation, reuse detection, logout."""

from datetime import UTC, datetime, timedelta

import jwt
import pytest
from httpx import AsyncClient, Response
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth_cookies import ACCESS_COOKIE, CSRF_HEADER, REFRESH_COOKIE
from app.core.config import settings
from app.models.refresh_token import RefreshToken
from app.models.user import User, UserRole
from app.services.auth_service import create_user

CSRF = {CSRF_HEADER: "1"}


async def _login(client: AsyncClient, db_session: AsyncSession, email: str) -> Response:
    await create_user(db_session, email=email, password="password123", full_name="Cookie User", role=UserRole.CANDIDATE)
    response = await client.post("/auth/login", json={"email": email, "password": "password123"})
    assert response.status_code == 200, response.text
    return response


def _set_cookie(response: Response, name: str) -> str | None:
    """The raw Set-Cookie header for `name`, if the response set one."""
    return next((h for h in response.headers.get_list("set-cookie") if h.startswith(f"{name}=")), None)


def _cookie_value(response: Response, name: str) -> str:
    header = _set_cookie(response, name)
    assert header is not None, f"{name} was not set"
    return header.split(";", 1)[0].split("=", 1)[1]


def _with_refresh(raw: str) -> dict:
    # An explicit Cookie header replaces the client's cookie jar for this request.
    return {"Cookie": f"{REFRESH_COOKIE}={raw}", **CSRF}


async def test_login_sets_httponly_cookies_scoped_to_the_api(client: AsyncClient, db_session: AsyncSession) -> None:
    response = await _login(client, db_session, "cookie-flags@example.com")

    access = _set_cookie(response, ACCESS_COOKIE).lower()
    refresh = _set_cookie(response, REFRESH_COOKIE).lower()
    assert "httponly" in access and "httponly" in refresh
    assert "samesite=lax" in access
    assert f"path={settings.API_V1_STR}".lower() in access
    # The refresh cookie only travels to the auth routes that use it.
    assert f"path={settings.API_V1_STR}/auth".lower() in refresh
    assert f"max-age={settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60}" in access


async def test_cookie_alone_authenticates_reads(client: AsyncClient, db_session: AsyncSession) -> None:
    await _login(client, db_session, "cookie-read@example.com")
    me = await client.get("/auth/me")  # no Authorization header: the jar sends the access cookie
    assert me.status_code == 200
    assert me.json()["email"] == "cookie-read@example.com"


async def test_cookie_authenticated_write_requires_csrf_header(client: AsyncClient, db_session: AsyncSession) -> None:
    login = await _login(client, db_session, "cookie-csrf@example.com")

    blocked = await client.patch("/candidates/me", json={"name": "New Name"})
    assert blocked.status_code == 403
    assert CSRF_HEADER in blocked.json()["detail"]

    allowed = await client.patch("/candidates/me", json={"name": "New Name"}, headers=CSRF)
    assert allowed.status_code == 200

    # Bearer-authenticated API clients aren't exposed to CSRF and don't need the header.
    token = login.json()["access_token"]
    bearer = await client.patch("/candidates/me", json={"name": "Bearer Name"}, headers={"Authorization": f"Bearer {token}"})
    assert bearer.status_code == 200


async def test_refresh_rotates_the_refresh_token(client: AsyncClient, db_session: AsyncSession) -> None:
    login = await _login(client, db_session, "cookie-rotate@example.com")
    first = _cookie_value(login, REFRESH_COOKIE)

    refreshed = await client.post("/auth/refresh", headers=_with_refresh(first))
    assert refreshed.status_code == 200, refreshed.text
    assert refreshed.json()["email"] == "cookie-rotate@example.com"
    second = _cookie_value(refreshed, REFRESH_COOKIE)
    assert second != first
    assert _set_cookie(refreshed, ACCESS_COOKIE) is not None

    # The new token works in turn.
    again = await client.post("/auth/refresh", headers=_with_refresh(second))
    assert again.status_code == 200


async def test_refresh_requires_csrf_header(client: AsyncClient, db_session: AsyncSession) -> None:
    login = await _login(client, db_session, "cookie-refresh-csrf@example.com")
    raw = _cookie_value(login, REFRESH_COOKIE)
    response = await client.post("/auth/refresh", headers={"Cookie": f"{REFRESH_COOKIE}={raw}"})
    assert response.status_code == 403


async def test_concurrent_refresh_within_grace_is_not_treated_as_theft(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    login = await _login(client, db_session, "cookie-grace@example.com")
    original = _cookie_value(login, REFRESH_COOKIE)

    first_tab = await client.post("/auth/refresh", headers=_with_refresh(original))
    newer = _cookie_value(first_tab, REFRESH_COOKIE)

    # A second tab sent the same (now replaced) token a moment later.
    second_tab = await client.post("/auth/refresh", headers=_with_refresh(original))
    assert second_tab.status_code == 200
    assert _set_cookie(second_tab, ACCESS_COOKIE) is not None
    assert _set_cookie(second_tab, REFRESH_COOKIE) is None  # keeps the newer refresh cookie

    # The session survived: the newer token still works.
    assert (await client.post("/auth/refresh", headers=_with_refresh(newer))).status_code == 200


async def test_grace_window_does_not_survive_logout(client: AsyncClient, db_session: AsyncSession) -> None:
    login = await _login(client, db_session, "cookie-grace-logout@example.com")
    original = _cookie_value(login, REFRESH_COOKIE)
    newer = _cookie_value(await client.post("/auth/refresh", headers=_with_refresh(original)), REFRESH_COOKIE)

    # The user logs out right after the rotation; the replaced token is still inside the grace window.
    assert (await client.post("/auth/logout", headers=_with_refresh(newer))).status_code == 204
    assert (await client.post("/auth/refresh", headers=_with_refresh(original))).status_code == 401


async def test_reused_refresh_token_revokes_the_whole_session(client: AsyncClient, db_session: AsyncSession) -> None:
    login = await _login(client, db_session, "cookie-reuse@example.com")
    stolen = _cookie_value(login, REFRESH_COOKIE)
    legit = _cookie_value(await client.post("/auth/refresh", headers=_with_refresh(stolen)), REFRESH_COOKIE)

    # Move the rotation outside the grace window, then replay the old token.
    long_ago = datetime.now(UTC) - timedelta(seconds=settings.REFRESH_REUSE_GRACE_SECONDS + 60)
    await db_session.execute(update(RefreshToken).where(RefreshToken.revoked_at.is_not(None)).values(revoked_at=long_ago))
    await db_session.commit()

    replay = await client.post("/auth/refresh", headers=_with_refresh(stolen))
    assert replay.status_code == 401
    # Both cookies are cleared on the failed refresh.
    assert "max-age=0" in _set_cookie(replay, ACCESS_COOKIE).lower()
    assert "max-age=0" in _set_cookie(replay, REFRESH_COOKIE).lower()

    # The legitimate user's newer token is revoked too: that session is over.
    assert (await client.post("/auth/refresh", headers=_with_refresh(legit))).status_code == 401


async def test_logout_revokes_the_session_and_clears_cookies(client: AsyncClient, db_session: AsyncSession) -> None:
    login = await _login(client, db_session, "cookie-logout@example.com")
    raw = _cookie_value(login, REFRESH_COOKIE)

    logout = await client.post("/auth/logout", headers=_with_refresh(raw))
    assert logout.status_code == 204
    assert "max-age=0" in _set_cookie(logout, ACCESS_COOKIE).lower()
    assert "max-age=0" in _set_cookie(logout, REFRESH_COOKIE).lower()

    assert (await client.post("/auth/refresh", headers=_with_refresh(raw))).status_code == 401


async def test_expired_refresh_token_is_rejected(client: AsyncClient, db_session: AsyncSession) -> None:
    login = await _login(client, db_session, "cookie-expired@example.com")
    raw = _cookie_value(login, REFRESH_COOKIE)
    await db_session.execute(update(RefreshToken).values(expires_at=datetime.now(UTC) - timedelta(minutes=1)))
    await db_session.commit()

    assert (await client.post("/auth/refresh", headers=_with_refresh(raw))).status_code == 401


async def test_deactivated_user_cannot_refresh(client: AsyncClient, db_session: AsyncSession) -> None:
    login = await _login(client, db_session, "cookie-inactive@example.com")
    raw = _cookie_value(login, REFRESH_COOKIE)
    await db_session.execute(update(User).where(User.email == "cookie-inactive@example.com").values(is_active=False))
    await db_session.commit()

    assert (await client.post("/auth/refresh", headers=_with_refresh(raw))).status_code == 401


async def test_refresh_tokens_are_stored_hashed(client: AsyncClient, db_session: AsyncSession) -> None:
    login = await _login(client, db_session, "cookie-hashed@example.com")
    raw = _cookie_value(login, REFRESH_COOKIE)
    stored = (await db_session.scalars(select(RefreshToken.token_hash))).all()
    assert raw not in stored
    assert all(len(h) == 64 for h in stored)


async def test_token_without_access_type_is_rejected(client: AsyncClient, db_session: AsyncSession) -> None:
    await _login(client, db_session, "cookie-typ@example.com")
    user_id = (await client.get("/auth/me")).json()["id"]
    forged = jwt.encode(
        {"sub": str(user_id), "exp": datetime.now(UTC) + timedelta(minutes=5)},
        settings.SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    response = await client.get("/auth/me", headers={"Authorization": f"Bearer {forged}"})
    assert response.status_code == 401


@pytest.mark.parametrize("path", ["/auth/refresh", "/auth/logout"])
async def test_refresh_and_logout_without_cookie(client: AsyncClient, path: str) -> None:
    response = await client.post(path, headers=CSRF)
    assert response.status_code == (401 if path == "/auth/refresh" else 204)
