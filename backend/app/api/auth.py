from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth_cookies import REFRESH_COOKIE, clear_auth_cookies, require_csrf_header, set_auth_cookies
from app.api.deps import get_current_user
from app.api.rate_limit import LOGIN_LIMIT, REFRESH_LIMIT, REGISTER_LIMIT, limit_by_ip
from app.database.session import get_db
from app.models.user import User
from app.schemas.auth import TokenResponse, UserLoginRequest, UserRegisterRequest, UserResponse
from app.services import auth_service, token_service
from app.services.auth_service import EmailAlreadyRegisteredError, InvalidCredentialsError
from app.services.token_service import InvalidRefreshTokenError

router = APIRouter()


@router.post(
    "/auth/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(limit_by_ip(REGISTER_LIMIT))],
)
async def register(payload: UserRegisterRequest, db: AsyncSession = Depends(get_db)) -> UserResponse:
    try:
        user = await auth_service.register_candidate(db, payload)
    except EmailAlreadyRegisteredError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    return UserResponse.model_validate(user)


@router.post("/auth/login", response_model=TokenResponse, dependencies=[Depends(limit_by_ip(LOGIN_LIMIT))])
async def login(payload: UserLoginRequest, response: Response, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    """Start a session. Browsers use the httpOnly cookies this sets; the access token is also returned
    for API clients that send it as a bearer header (it expires in ACCESS_TOKEN_EXPIRE_MINUTES)."""
    try:
        user = await auth_service.authenticate_user(db, payload.email, payload.password)
    except InvalidCredentialsError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc

    session = await token_service.start_session(db, user)
    set_auth_cookies(response, session.access_token, session.refresh_token)
    return TokenResponse(access_token=session.access_token, user=UserResponse.model_validate(user))


@router.post(
    "/auth/refresh",
    response_model=UserResponse,
    dependencies=[Depends(require_csrf_header), Depends(limit_by_ip(REFRESH_LIMIT))],
)
async def refresh(request: Request, response: Response, db: AsyncSession = Depends(get_db)) -> UserResponse | JSONResponse:
    """Swap the refresh cookie for a new access cookie (and a new refresh cookie)."""
    raw = request.cookies.get(REFRESH_COOKIE)
    if not raw:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated.")
    try:
        session = await token_service.rotate(db, raw)
    except InvalidRefreshTokenError:
        # Cookies set on the injected `response` are dropped when an exception is raised, so build
        # the 401 directly and clear both cookies on it.
        expired = JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"detail": "Your session has ended. Please log in again."},
        )
        clear_auth_cookies(expired)
        return expired
    set_auth_cookies(response, session.access_token, session.refresh_token)
    return UserResponse.model_validate(session.user)


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_csrf_header)])
async def logout(request: Request, response: Response, db: AsyncSession = Depends(get_db)) -> None:
    raw = request.cookies.get(REFRESH_COOKIE)
    if raw:
        await token_service.end_session(db, raw)
    clear_auth_cookies(response)


@router.get("/auth/me", response_model=UserResponse)
async def read_current_user(current_user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(current_user)

