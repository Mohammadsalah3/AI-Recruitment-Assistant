from fastapi import APIRouter

from app.api import analyze, applications, auth, candidates, chat, health, jobs, profile, results, screening

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(auth.router, tags=["auth"])
api_router.include_router(jobs.router, tags=["jobs"])
api_router.include_router(candidates.router, tags=["candidates"])
api_router.include_router(profile.router, tags=["profile"])
api_router.include_router(applications.router, tags=["applications"])
api_router.include_router(analyze.router, tags=["analysis"])
api_router.include_router(results.router, tags=["results"])
api_router.include_router(chat.router, tags=["chat"])
api_router.include_router(screening.router, tags=["screening"])
