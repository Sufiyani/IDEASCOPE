"""
IdeaScope – Quotas service (AI usage tracking).
Owner: Member 3 (Sarmad Arshad)
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from app.models.quota import Quota
from app.schemas.quotas import QuotaCreate, QuotaUpdate


def get_quota_status(db: Session, entity_type: str, entity_id: int | None) -> dict:
    """
    Helper function to get quota status for an entity.
    Returns a dict with current usage and limits.
    """
    quota = (
        db.query(Quota)
        .filter(Quota.entity_type == entity_type, Quota.entity_id == entity_id)
        .first()
    )

    if not quota:
        return {
            "exists": False,
            "used_requests": 0,
            "used_tokens": 0,
            "limit_requests": 0,
            "limit_tokens": 0,
        }

    return {
        "exists": True,
        "used_requests": quota.used_requests,
        "used_tokens": quota.used_tokens,
        "limit_requests": quota.limit_requests,
        "limit_tokens": quota.limit_tokens,
        "period_start": quota.period_start,
        "period_end": quota.period_end,
    }


def increment_quota(
    db: Session, entity_type: str, entity_id: int | None, requests: int, tokens: int
) -> bool:
    """
    Helper function to increment quota usage.
    Returns True if successful, False if quota not found.
    """
    quota = (
        db.query(Quota)
        .filter(Quota.entity_type == entity_type, Quota.entity_id == entity_id)
        .first()
    )

    if not quota:
        return False

    quota.used_requests += requests
    quota.used_tokens += tokens
    db.commit()
    return True


def upsert_quota(
    db: Session,
    entity_type: str,
    entity_id: int | None,
    period: str,
    limit_requests: int,
    limit_tokens: int,
    period_start: datetime,
    period_end: datetime,
) -> Quota:
    """
    Helper function to create or update a quota.
    If quota exists, updates it. Otherwise creates new.
    """
    quota = (
        db.query(Quota)
        .filter(Quota.entity_type == entity_type, Quota.entity_id == entity_id)
        .first()
    )

    if quota:
        quota.period = period
        quota.limit_requests = limit_requests
        quota.limit_tokens = limit_tokens
        quota.period_start = period_start
        quota.period_end = period_end
    else:
        quota = Quota(
            entity_type=entity_type,
            entity_id=entity_id,
            period=period,
            limit_requests=limit_requests,
            limit_tokens=limit_tokens,
            period_start=period_start,
            period_end=period_end,
            used_requests=0,
            used_tokens=0,
        )
        db.add(quota)

    db.commit()
    db.refresh(quota)
    return quota


class QuotaService:
    """Service for managing AI usage quotas."""

    def __init__(self, db: Session):
        self.db = db

    def create_quota(self, data: QuotaCreate) -> Quota:
        """Create a new quota."""
        quota = Quota(
            entity_type=data.entity_type,
            entity_id=data.entity_id,
            period=data.period,
            limit_requests=data.limit_requests,
            limit_tokens=data.limit_tokens,
            period_start=data.period_start,
            period_end=data.period_end,
        )
        self.db.add(quota)
        self.db.commit()
        self.db.refresh(quota)
        return quota

    def list_quotas(
        self,
        skip: int = 0,
        limit: int = 100,
        entity_type: str | None = None,
        entity_id: int | None = None,
    ) -> list[Quota]:
        """List quotas with filters."""
        query = self.db.query(Quota)

        if entity_type:
            query = query.filter(Quota.entity_type == entity_type)
        if entity_id is not None:
            query = query.filter(Quota.entity_id == entity_id)

        return query.offset(skip).limit(limit).all()

    def get_quota(self, quota_id: int) -> Quota | None:
        """Get a quota by ID."""
        return self.db.query(Quota).filter(Quota.id == quota_id).first()

    def update_quota(self, quota_id: int, data: QuotaUpdate) -> Quota | None:
        """Update a quota."""
        quota = self.get_quota(quota_id)
        if not quota:
            return None

        update_data = data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(quota, key, value)

        self.db.commit()
        self.db.refresh(quota)
        return quota

    def increment_usage(
        self, entity_type: str, entity_id: int | None, requests: int, tokens: int
    ) -> bool:
        """Increment usage for an entity's quota."""
        quota = (
            self.db.query(Quota)
            .filter(
                Quota.entity_type == entity_type,
                Quota.entity_id == entity_id,
            )
            .first()
        )

        if not quota:
            return False

        quota.used_requests += requests
        quota.used_tokens += tokens
        self.db.commit()
        return True
