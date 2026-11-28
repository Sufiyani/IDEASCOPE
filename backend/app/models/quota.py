"""
IdeaScope – Quota model.
Owner: Member 3 (Sarmad Arshad)

Table: quotas
Per-year per-category project slot limits.
"""

from __future__ import annotations

from sqlalchemy import CheckConstraint, SmallInteger, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Quota(Base):
    __tablename__ = "quotas"

    __table_args__ = (
        UniqueConstraint("year", "category_id", name="uq_quotas_year_category"),
        CheckConstraint("year >= 2000 AND year <= 2100", name="ck_quotas_year"),
        CheckConstraint("max_projects >= 0", name="ck_quotas_max_projects"),
        CheckConstraint("used >= 0", name="ck_quotas_used"),
    )

    year: Mapped[int] = mapped_column(SmallInteger, primary_key=True, autoincrement=False)
    category_id: Mapped[int] = mapped_column(SmallInteger, primary_key=True, autoincrement=False)
    max_projects: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    used: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
