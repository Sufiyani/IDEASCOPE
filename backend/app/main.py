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
    documents,
    groups,
    health,
    jobs,
    notifications,
    proposals,
    quotas,
    reports,
    review,
    users,
)
from app.routers import settings as settings_router

_docs = settings.enable_api_docs
app = FastAPI(
    title="IdeaScope API",
    version="1.0.0",
    docs_url="/docs" if _docs else None,
    redoc_url="/redoc" if _docs else None,
    openapi_url="/openapi.json" if _docs else None,
)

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

# Member 3 routers (no /api prefix)
app.include_router(abstracts.router)
app.include_router(proposals.router)
app.include_router(quotas.router)
app.include_router(settings_router.router)

# Member 1 routers
app.include_router(reports.router)
app.include_router(documents.router)
app.include_router(review.router)
app.include_router(notifications.router)
