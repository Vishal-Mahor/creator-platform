from fastapi import APIRouter

from app.api.v1 import (
    auth,
    drafts,
    health,
    jobs,
    publishing,
    schedules,
    scripts,
    settings,
    social,
    trends,
    videos,
)

api_router = APIRouter()
for module in (health, auth, settings, trends, scripts, videos, drafts, social, schedules, publishing, jobs):
    api_router.include_router(module.router)
