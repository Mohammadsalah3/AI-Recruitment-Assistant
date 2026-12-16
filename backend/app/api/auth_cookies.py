"""httpOnly auth cookies and the CSRF guard that cookie authentication needs."""

from fastapi import HTTPException, Request, Response, status

from app.core.config import settings

ACCESS_COOKIE = "ra_access"
REFRESH_COOKIE = "ra_refresh"

# Requests authenticated by cookie that change state must carry this header. A cross-site form or
# link can't set custom headers, and a cross-origin fetch that sets one is blocked by CORS unless
# its origin is allowed, so the header proves the request came from our own frontend.
CSRF_HEADER = "X-CSRF-Protection"
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


def _cookie_kwargs() -> dict:
    return {
        "httponly": True,
        "secure": settings.cookie_secure,
        "samesite": settings.COOKIE_SAMESITE,
        "domain": settings.COOKIE_DOMAIN,
    }


# The access cookie goes to every API route; the refresh cookie only to the auth routes that use it.
_ACCESS_PATH = settings.API_V1_STR
_REFRESH_PATH = f"{settings.API_V1_STR}/auth"


def set_auth_cookies(response: Response, access_token: str, refresh_token: str | None) -> None:
    response.set_cookie(
        ACCESS_COOKIE,
        access_token,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path=_ACCESS_PATH,
        **_cookie_kwargs(),
    )
    if refresh_token is not None:
        response.set_cookie(
            REFRESH_COOKIE,
            refresh_token,
            max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
            path=_REFRESH_PATH,
            **_cookie_kwargs(),
        )


def clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(ACCESS_COOKIE, path=_ACCESS_PATH, **_cookie_kwargs())
    response.delete_cookie(REFRESH_COOKIE, path=_REFRESH_PATH, **_cookie_kwargs())


def require_csrf_header(request: Request) -> None:
    if request.method not in SAFE_METHODS and not request.headers.get(CSRF_HEADER):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Missing {CSRF_HEADER} header.",
        )
