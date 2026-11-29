"""
IdeaScope – Quotas router (AI usage tracking).
Owner: Member 3 (Sarmad Arshad)
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.quotas import QuotaCreate, QuotaResponse, QuotaUpdate
from app.services.quota_service import QuotaService

router = APIRouter(prefix="/quotas", tags=["quotas"])


@router.get("/", response_model=list[QuotaResponse])
async def list_quotas(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    skip: int = 0,
    limit: int = 100,
    entity_type: str | None = None,
    entity_id: int | None = None,
):
    """List all quotas with filters."""
    service = QuotaService(db)
    return service.list_quotas(skip, limit, entity_type, entity_id)


@router.post("/", response_model=QuotaResponse, status_code=status.HTTP_201_CREATED)
async def create_quota(
    quota: QuotaCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    """Create a new quota."""
    service = QuotaService(db)
    return service.create_quota(quota)


@router.put("/{quota_id}", response_model=QuotaResponse)
async def update_quota(
    quota_id: int,
    update_data: QuotaUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    """Update a quota."""
    service = QuotaService(db)
    updated = service.update_quota(quota_id, update_data)
    if not updated:
        raise HTTPException(status_code=404, detail="Quota not found")
    return updated
