"""
IdeaScope – Quotas router.
Owner: Member 3 (Sarmad Arshad)

Admin endpoints for quota management + student read-only status.
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, require_admin
from app.models.user import User
from app.schemas.quotas import QuotaListResponse, QuotaResponse, QuotaStatusResponse, QuotaUpsert
from app.services.quota_service import get_quota_status, get_quotas_for_year, upsert_quota

router = APIRouter(tags=["Quotas"])


@router.get("/quotas", response_model=QuotaListResponse, summary="List quotas for a year")
def list_quotas(
    year: int = Query(..., ge=2000, le=2100),
    db: Session = Depends(get_db),
    _user: User = Depends(require_admin),
):
    """
    Admin: retrieve all quotas for a specific year.
    """
    quotas = get_quotas_for_year(db, year)
    return QuotaListResponse(year=year, quotas=quotas)


@router.put("/quotas/{year}", response_model=QuotaResponse, summary="Set quota")
def set_quota(
    year: int,
    data: QuotaUpsert,
    db: Session = Depends(get_db),
    _user: User = Depends(require_admin),
):
    """
    Admin: set quota for a category in a specific year.
    """
    quota = upsert_quota(db, year, data.category_id, data.max_projects)
    db.commit()
    return quota


@router.get("/quotas/status", response_model=QuotaStatusResponse, summary="Get quota status")
def quota_status(
    year: int = Query(..., ge=2000, le=2100),
    category_id: int = Query(..., ge=1, le=12),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """
    Student/admin: check quota availability for a category/year.
    """
    status = get_quota_status(db, year, category_id)
    return status
