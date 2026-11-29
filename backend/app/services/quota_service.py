"""
IdeaScope – Quotas service (acceptance limits per category/SDG).
Owner: Member 3 (Sarmad Arshad)

Manages yearly acceptance quotas: how many projects can be accepted
per category/SDG in a given year.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.quota import Quota
from app.schemas.quotas import QuotaCreate, QuotaUpdate


class QuotaService:
    """Service for managing acceptance quotas."""

    def __init__(self, db: Session):
        self.db = db

    def create_quota(self, data: QuotaCreate) -> Quota:
        """Create a new quota."""
        quota = Quota(
            year=data.year,
            kind=data.kind,
            category_id=data.category_id,
            sdg_number=data.sdg_number,
            max_count=data.max_count,
        )
        self.db.add(quota)
        self.db.commit()
        self.db.refresh(quota)
        return quota

    def list_quotas(
        self,
        skip: int = 0,
        limit: int = 100,
        year: int | None = None,
        kind: str | None = None,
        category_id: int | None = None,
        sdg_number: int | None = None,
    ) -> list[Quota]:
        """List quotas with filters."""
        query = self.db.query(Quota)

        if year is not None:
            query = query.filter(Quota.year == year)
        if kind:
            query = query.filter(Quota.kind == kind)
        if category_id is not None:
            query = query.filter(Quota.category_id == category_id)
        if sdg_number is not None:
            query = query.filter(Quota.sdg_number == sdg_number)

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

    def get_category_quota(self, year: int, category_id: int) -> Quota | None:
        """Get quota for a specific category in a year."""
        return (
            self.db.query(Quota)
            .filter(
                Quota.year == year,
                Quota.kind == "category",
                Quota.category_id == category_id,
            )
            .first()
        )

    def get_sdg_quota(self, year: int, sdg_number: int) -> Quota | None:
        """Get quota for a specific SDG in a year."""
        return (
            self.db.query(Quota)
            .filter(
                Quota.year == year,
                Quota.kind == "sdg",
                Quota.sdg_number == sdg_number,
            )
            .first()
        )
