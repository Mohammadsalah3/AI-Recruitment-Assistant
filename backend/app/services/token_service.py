"""Login sessions: short-lived access tokens plus rotating, revocable refresh tokens."""

import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import create_access_token, hash_refresh_token, new_refresh_token
from app.models.refresh_token import RefreshToken
from app.models.user import User

logger = logging.getLogger(__name__)


class InvalidRefreshTokenError(Exception):
    """The refresh token is unknown, expired, revoked, or belongs to an inactive user."""


@dataclass(frozen=True)
class SessionTokens:
    access_token: str
    # None when the presented refresh token stays valid (the concurrent-refresh grace case): the
    # browser already holds the newer refresh cookie, so it must not be overwritten.
    refresh_token: str | None
    user: User


def _now() -> datetime:
    return datetime.now(UTC)


def _access_token_for(user: User) -> str:
    return create_access_token(subject=str(user.id), extra_claims={"role": user.role.value})


async def _add_refresh_token(db: AsyncSession, user_id: int, family_id: str) -> tuple[str, RefreshToken]:
    raw = new_refresh_token()
    row = RefreshToken(
        user_id=user_id,
        family_id=family_id,
        token_hash=hash_refresh_token(raw),
        expires_at=_now() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )
    db.add(row)
    await db.flush()
    return raw, row


async def start_session(db: AsyncSession, user: User) -> SessionTokens:
    """Begin a new login session (a new refresh-token family) for an authenticated user."""
    # Housekeeping: drop this user's expired tokens so the table doesn't grow without bound.
    await db.execute(delete(RefreshToken).where(RefreshToken.user_id == user.id, RefreshToken.expires_at < _now()))
    raw, _ = await _add_refresh_token(db, user.id, str(uuid.uuid4()))
    await db.commit()
    return SessionTokens(access_token=_access_token_for(user), refresh_token=raw, user=user)


async def _revoke_family(db: AsyncSession, family_id: str) -> None:
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=_now())
    )


async def rotate(db: AsyncSession, raw_token: str) -> SessionTokens:
    """Exchange a refresh token for a new access token and a new refresh token.

    Raises InvalidRefreshTokenError if the token can't be used. A revoked token presented again after
    the grace window means it was copied, so its whole family (login session) is revoked.
    """
    token = await db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(raw_token)).with_for_update()
    )
    if token is None:
        raise InvalidRefreshTokenError("Unknown refresh token.")

    now = _now()
    if token.revoked_at is not None:
        within_grace = token.replaced_by_id is not None and now - token.revoked_at <= timedelta(
            seconds=settings.REFRESH_REUSE_GRACE_SECONDS
        )
        # The grace only covers a race with a still-live session: if the replacement has itself been
        # revoked (logout or reuse detection) or expired, the session is over.
        replacement = await db.get(RefreshToken, token.replaced_by_id) if within_grace else None
        within_grace = replacement is not None and replacement.revoked_at is None and replacement.expires_at > now
        if within_grace:
            # Another tab refreshed a moment ago; hand out an access token, keep the newer refresh cookie.
            user = await db.get(User, token.user_id)
            # Commit (nothing changed) to release the row lock; unlike rollback it doesn't expire `user`.
            await db.commit()
            if user is None or not user.is_active:
                raise InvalidRefreshTokenError("User is inactive.")
            return SessionTokens(access_token=_access_token_for(user), refresh_token=None, user=user)
        logger.warning("Refresh token reuse detected for user %s; revoking session %s", token.user_id, token.family_id)
        await _revoke_family(db, token.family_id)
        await db.commit()
        raise InvalidRefreshTokenError("Refresh token was already used.")

    if token.expires_at <= now:
        await db.rollback()
        raise InvalidRefreshTokenError("Refresh token expired.")

    user = await db.get(User, token.user_id)
    if user is None or not user.is_active:
        await _revoke_family(db, token.family_id)
        await db.commit()
        raise InvalidRefreshTokenError("User is inactive.")

    raw, replacement = await _add_refresh_token(db, user.id, token.family_id)
    token.revoked_at = now
    token.replaced_by_id = replacement.id
    await db.commit()
    return SessionTokens(access_token=_access_token_for(user), refresh_token=raw, user=user)


async def end_session(db: AsyncSession, raw_token: str) -> None:
    """Log out: revoke every refresh token in the presented token's session."""
    family_id = await db.scalar(
        select(RefreshToken.family_id).where(RefreshToken.token_hash == hash_refresh_token(raw_token))
    )
    if family_id is not None:
        await _revoke_family(db, family_id)
        await db.commit()
