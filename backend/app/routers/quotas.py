"""
IdeaScope – Quotas router (acceptance limits per category/SDG).
Owner: Member 3 (Sarmad Arshad)
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.audit import write_audit
from app.core.deps import get_current_user, get_db, require_admin
from app.models.user import User
from app.schemas.quotas import QuotaCreate, QuotaResponse, QuotaUpdate
from app.services.quota_service import QuotaService

router = APIRouter(prefix="/quotas", tags=["quotas"])


@router.get("", response_model=list[QuotaResponse])
async def list_quotas(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    skip: int = 0,
    limit: int = 100,
    year: int | None = None,
    kind: str | None = None,
    category_id: int | None = None,
    sdg_number: int | None = None,
):
    """List all quotas with filters."""
    service = QuotaService(db)
    return service.list_quotas(skip, limit, year, kind, category_id, sdg_number)


@router.get("/status")
def get_quota_status(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    year: int | None = None,
):
    """Used vs limit per category (primary only) and per SDG, plus a groups summary."""
    from app.services.proposal_service import academic_year
    from app.services.quota_service import quota_status

    return quota_status(db, year or academic_year(db))


@router.post("", response_model=QuotaResponse, status_code=status.HTTP_201_CREATED)
async def create_quota(
    quota: QuotaCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
):
    """Create a new quota (admin only)."""
    service = QuotaService(db)
    created = service.create_quota(quota)
    write_audit(db, current_user.id, "quota.created", "Quota", created.id, quota.model_dump())
    db.commit()
    return created


@router.put("/{quota_id}", response_model=QuotaResponse)
async def update_quota(
    quota_id: int,
    update_data: QuotaUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
):
    """Update a quota (admin only)."""
    service = QuotaService(db)
    updated = service.update_quota(quota_id, update_data)
    if not updated:
        raise HTTPException(status_code=404, detail="Quota not found")
    write_audit(
        db,
        current_user.id,
        "quota.updated",
        "Quota",
        quota_id,
        update_data.model_dump(exclude_unset=True),
    )
    db.commit()
    return updated
