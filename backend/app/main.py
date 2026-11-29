"""
IdeaScope – FastAPI application entry point.
Owner: Member 2 (Sufiyaan Imran)
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.routers import (
    abstracts,
    auth,
    groups,
    health,
    jobs,
    proposals,
    quotas,
    users,
)
from app.routers import settings as settings_router

app = FastAPI(title="IdeaScope API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(auth.router, prefix="/auth")
app.include_router(users.router, prefix="/users")
app.include_router(groups.router, prefix="/groups")
app.include_router(jobs.router, prefix="/jobs")

# Member 3 routers
app.include_router(abstracts.router, prefix="/api")
app.include_router(proposals.router, prefix="/api")
app.include_router(quotas.router, prefix="/api")
app.include_router(settings_router.router, prefix="/api")

# Member 1 routers: add include_router lines here
