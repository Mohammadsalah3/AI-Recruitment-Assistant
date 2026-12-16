from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password, verify_password
from app.models.user import User, UserRole
from app.schemas.auth import UserRegisterRequest


class EmailAlreadyRegisteredError(Exception):
    """Raised when registering with an email that already has an account."""


class InvalidCredentialsError(Exception):
    """Raised when login credentials don't match an active account."""


async def get_user_by_email(db: AsyncSession, email: str) -> User | None:
    result = await db.execute(select(User).where(User.email == email))
    return result.scalar_one_or_none()


async def create_user(db: AsyncSession, *, email: str, password: str, full_name: str, role: UserRole) -> User:
    existing = await get_user_by_email(db, email)
    if existing is not None:
        raise EmailAlreadyRegisteredError(f"An account with email {email} already exists.")

    user = User(email=email, hashed_password=hash_password(password), full_name=full_name, role=role)
    db.add(user)
    try:
        await db.commit()
    except IntegrityError as exc:
        # Two concurrent registrations can both pass the check above; the unique index decides.
        await db.rollback()
        raise EmailAlreadyRegisteredError(f"An account with email {email} already exists.") from exc
    await db.refresh(user)
    return user


async def register_candidate(db: AsyncSession, payload: UserRegisterRequest) -> User:
    return await create_user(
        db, email=payload.email, password=payload.password, full_name=payload.full_name, role=UserRole.CANDIDATE
    )


async def authenticate_user(db: AsyncSession, email: str, password: str) -> User:
    user = await get_user_by_email(db, email)
    if user is None or not user.is_active or not verify_password(password, user.hashed_password):
        raise InvalidCredentialsError("Incorrect email or password.")
    return user
