"""
IdeaScope – Quota service.
Owner: Member 3 (Sarmad Arshad)

Business logic for quota management and usage tracking.
"""

from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.models.category import Category
from app.models.quota import Quota
from app.schemas.quotas import QuotaResponse, QuotaStatusResponse


def get_quotas_for_year(db: Session, year: int) -> list[QuotaResponse]:
    """
    Retrieve all quotas for a given year (all categories).
    If a category has no quota row, it's not returned.
    """
    stmt = select(Quota).where(Quota.year == year).order_by(Quota.category_id)
    rows = db.scalars(stmt).all()
    return [
        QuotaResponse(
            year=q.year,
            category_id=q.category_id,
            max_projects=q.max_projects,
            used=q.used,
            available=q.max_projects - q.used,
        )
        for q in rows
    ]


def upsert_quota(db: Session, year: int, category_id: int, max_projects: int) -> QuotaResponse:
    """
    Admin sets quota for a category in a specific year.
    Creates or updates the quota row.
    """
    # Validate category exists
    cat = db.get(Category, category_id)
    if cat is None:
        raise HTTPException(status_code=404, detail="category_not_found")

    stmt = select(Quota).where(and_(Quota.year == year, Quota.category_id == category_id))
    quota = db.scalar(stmt)

    if quota is None:
        quota = Quota(year=year, category_id=category_id, max_projects=max_projects, used=0)
        db.add(quota)
    else:
        quota.max_projects = max_projects

    db.flush()
    return QuotaResponse(
        year=quota.year,
        category_id=quota.category_id,
        max_projects=quota.max_projects,
        used=quota.used,
        available=quota.max_projects - quota.used,
    )


def get_quota_status(db: Session, year: int, category_id: int) -> QuotaStatusResponse:
    """
    Student read-only: check quota availability for a category/year.
    """
    # Validate category exists
    cat = db.get(Category, category_id)
    if cat is None:
        raise HTTPException(status_code=404, detail="category_not_found")

    stmt = select(Quota).where(and_(Quota.year == year, Quota.category_id == category_id))
    quota = db.scalar(stmt)

    if quota is None:
        # No quota configured = unlimited (or zero)
        return QuotaStatusResponse(
            year=year,
            category_id=category_id,
            category_name=cat.name,
            max_projects=0,
            used=0,
            available=0,
            is_full=True,  # Treat missing quota as full to prevent submissions
        )

    return QuotaStatusResponse(
        year=year,
        category_id=category_id,
        category_name=cat.name,
        max_projects=quota.max_projects,
        used=quota.used,
        available=quota.max_projects - quota.used,
        is_full=(quota.used >= quota.max_projects),
    )


def increment_quota(db: Session, year: int, category_id: int) -> None:
    """
    Increment used count when a final scope is confirmed.
    Raises 400 if quota is full.
    """
    stmt = select(Quota).where(
        and_(Quota.year == year, Quota.category_id == category_id)
    ).with_for_update()
    quota = db.scalar(stmt)

    if quota is None:
        raise HTTPException(status_code=400, detail="quota_not_configured")

    if quota.used >= quota.max_projects:
        raise HTTPException(status_code=400, detail="quota_full")

    quota.used += 1
    db.flush()
