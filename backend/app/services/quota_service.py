"""
IdeaScope – Quotas service (AI usage tracking).
Owner: Member 3 (Sarmad Arshad)
"""

from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from app.models.quota import Quota
from app.schemas.quotas import QuotaCreate, QuotaUpdate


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
        entity_type: Optional[str] = None,
        entity_id: Optional[int] = None,
    ) -> list[Quota]:
        """List quotas with filters."""
        query = self.db.query(Quota)

        if entity_type:
            query = query.filter(Quota.entity_type == entity_type)
        if entity_id is not None:
            query = query.filter(Quota.entity_id == entity_id)

        return query.offset(skip).limit(limit).all()

    def get_quota(self, quota_id: int) -> Optional[Quota]:
        """Get a quota by ID."""
        return self.db.query(Quota).filter(Quota.id == quota_id).first()

    def update_quota(self, quota_id: int, data: QuotaUpdate) -> Optional[Quota]:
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
        self, entity_type: str, entity_id: Optional[int], requests: int, tokens: int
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
