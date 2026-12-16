"""Minimal sliding-window rate limiting, used as FastAPI dependencies.

State is kept in process memory, so limits apply per worker process and reset on restart. That is
enough to stop password brute-forcing and runaway LLM spend from a single client on a small
deployment; move to a shared store (e.g. Redis) before running several workers or instances.

Client IPs come from the direct connection. Behind a reverse proxy, run uvicorn with
--proxy-headers/--forwarded-allow-ips so request.client reflects the real client.
"""

import math
import time
from collections import deque
from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from typing import Any

from fastapi import Depends, HTTPException, Request, status

from app.api.deps import get_current_user
from app.core.config import settings
from app.models.user import User


@dataclass(frozen=True)
class RateLimit:
    scope: str
    limit: int
    window_seconds: float


# Unauthenticated endpoints, keyed by client IP.
LOGIN_LIMIT = RateLimit("login", limit=10, window_seconds=60)
REGISTER_LIMIT = RateLimit("register", limit=10, window_seconds=3600)
# Normal use is one refresh per tab every ~15 minutes; this only stops hammering.
REFRESH_LIMIT = RateLimit("refresh", limit=30, window_seconds=60)

# LLM/embedding-backed endpoints, keyed by user, to cap provider spend per account.
AI_GENERATION_LIMIT = RateLimit("ai_generation", limit=20, window_seconds=600)
RESUME_UPLOAD_LIMIT = RateLimit("resume_upload", limit=20, window_seconds=600)
SCREENING_LIMIT = RateLimit("screening", limit=10, window_seconds=600)
CHAT_LIMIT = RateLimit("chat", limit=30, window_seconds=600)

_MAX_TRACKED_KEYS = 10_000


class RateLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = {}

    def reset(self) -> None:
        self._hits.clear()

    def hit(self, key: str, rule: RateLimit) -> float | None:
        """Record a request. Returns None if allowed, else the seconds until a slot frees up."""
        now = time.monotonic()
        window_start = now - rule.window_seconds
        hits = self._hits.setdefault(key, deque())
        while hits and hits[0] <= window_start:
            hits.popleft()

        if len(hits) >= rule.limit:
            return max(0.0, hits[0] + rule.window_seconds - now)

        hits.append(now)
        if len(self._hits) > _MAX_TRACKED_KEYS:
            self._prune(now)
        return None

    def _prune(self, now: float) -> None:
        # Drop keys with no recent activity so memory stays bounded. One hour covers every window.
        stale = [k for k, hits in self._hits.items() if not hits or hits[-1] <= now - 3600]
        for key in stale:
            del self._hits[key]


limiter = RateLimiter()


def _enforce(key: str, rule: RateLimit) -> None:
    if not settings.RATE_LIMIT_ENABLED:
        return
    retry_after = limiter.hit(key, rule)
    if retry_after is not None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests. Please wait a moment and try again.",
            headers={"Retry-After": str(max(1, math.ceil(retry_after)))},
        )


def limit_by_ip(rule: RateLimit) -> Callable[..., Coroutine[Any, Any, None]]:
    async def dependency(request: Request) -> None:
        client_ip = request.client.host if request.client else "unknown"
        _enforce(f"{rule.scope}:ip:{client_ip}", rule)

    return dependency


def limit_by_user(rule: RateLimit) -> Callable[..., Coroutine[Any, Any, None]]:
    async def dependency(user: User = Depends(get_current_user)) -> None:
        _enforce(f"{rule.scope}:user:{user.id}", rule)

    return dependency
