"""Version 1 API router aggregation."""
from fastapi import APIRouter

from app.api.v1.endpoints import (
    admin,
    auth,
    challenges,
    colleges,
    discover,
    health,
    learning_requests,
    learning_sessions,
    messages,
    notifications,
    profiles,
    quick_help,
    reputation,
    skills,
    users,
    wallet,
)

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(users.router)
api_v1_router.include_router(profiles.router)
api_v1_router.include_router(discover.router)
api_v1_router.include_router(quick_help.router)
api_v1_router.include_router(learning_requests.router)
api_v1_router.include_router(learning_sessions.router)
api_v1_router.include_router(messages.router)
api_v1_router.include_router(notifications.router)
api_v1_router.include_router(wallet.router)
api_v1_router.include_router(reputation.router)
api_v1_router.include_router(challenges.router)
api_v1_router.include_router(colleges.router)
api_v1_router.include_router(skills.router)
api_v1_router.include_router(admin.router)
