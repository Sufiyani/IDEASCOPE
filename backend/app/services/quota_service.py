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


# ── quota status (used vs limit) ─────────────────────────────────────────────

ACCEPTED_STATUSES = ("accepted", "accepted_with_modifications")
NEAR_FULL = 0.8  # same rule as the AI quota warning (warn at 80%)


def _level(used: int, limit: int | None) -> str:
    if limit is None:
        return "no_limit"
    if used >= limit:
        return "full"
    if limit and used / limit >= NEAR_FULL:
        return "near_full"
    return "ok"


def _row(used: int, limit: int | None) -> dict:
    return {
        "limit": limit,
        "used": used,
        "remaining": None if limit is None else max(limit - used, 0),
        "level": _level(used, limit),
    }


def quota_status(db: Session, year: int) -> dict:
    """Used vs limit for every category (primary category only) and every SDG.

    'used' counts accepted proposals of that year through their Final Scope; every SDG
    of the scope counts. Also a header line for the admin dashboard: groups, accepted,
    in progress, disapproved and groups without a proposal this year.
    """
    from sqlalchemy import func, select

    from app.models.category import Category
    from app.models.final_scope import FinalScope
    from app.models.final_scope_sdg import final_scope_sdgs
    from app.models.group import Group
    from app.models.proposal import Proposal
    from app.models.sdg import SDG

    quotas = db.scalars(select(Quota).where(Quota.year == year)).all()
    category_limits = {q.category_id: q.max_count for q in quotas if q.kind == "category"}
    sdg_limits = {q.sdg_number: q.max_count for q in quotas if q.kind == "sdg"}

    accepted = (Proposal.year == year) & Proposal.status.in_(ACCEPTED_STATUSES)
    category_used = dict(
        db.execute(
            select(FinalScope.primary_category_id, func.count())
            .join(Proposal, Proposal.id == FinalScope.proposal_id)
            .where(accepted)
            .group_by(FinalScope.primary_category_id)
        ).all()
    )
    sdg_used = dict(
        db.execute(
            select(final_scope_sdgs.c.sdg_number, func.count())
            .join(FinalScope, FinalScope.id == final_scope_sdgs.c.final_scope_id)
            .join(Proposal, Proposal.id == FinalScope.proposal_id)
            .where(accepted)
            .group_by(final_scope_sdgs.c.sdg_number)
        ).all()
    )

    # latest proposal of each group this year
    latest_ids = (
        select(func.max(Proposal.id)).where(Proposal.year == year).group_by(Proposal.group_id)
    )
    statuses = list(db.scalars(select(Proposal.status).where(Proposal.id.in_(latest_ids))))
    total_groups = db.scalar(select(func.count()).select_from(Group)) or 0
    n_accepted = sum(s in ACCEPTED_STATUSES for s in statuses)
    n_disapproved = sum(s == "disapproved" for s in statuses)

    categories = db.scalars(select(Category).order_by(Category.id)).all()
    sdgs = db.scalars(select(SDG).order_by(SDG.number)).all()
    return {
        "year": year,
        "summary": {
            "groups": total_groups,
            "accepted": n_accepted,
            "in_progress": len(statuses) - n_accepted - n_disapproved,
            "disapproved": n_disapproved,
            "no_proposal": max(total_groups - len(statuses), 0),
        },
        "categories": [
            {
                "category_id": c.id,
                "name": c.name,
                **_row(category_used.get(c.id, 0), category_limits.get(c.id)),
            }
            for c in categories
        ],
        "sdgs": [
            {
                "sdg_number": s.number,
                "name": s.name,
                **_row(sdg_used.get(s.number, 0), sdg_limits.get(s.number)),
            }
            for s in sdgs
        ],
    }
