"""
IdeaScope – Quota model for category/SDG acceptance limits.
Owner: Member 3 (Sarmad Arshad)

Table: quotas
Tracks yearly acceptance limits per category and SDG.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    SmallInteger,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Quota(Base):
    """Yearly acceptance quota per category or SDG."""

    __tablename__ = "quotas"

    __table_args__ = (
        UniqueConstraint(
            "year", "kind", "category_id", "sdg_number", name="uq_quotas_year_kind_entity"
        ),
    )

    # Primary key
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)

    # Year and type
    year: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False)  # 'category' or 'sdg'

    # Entity (one of these is set, the other is null)
    category_id: Mapped[int | None] = mapped_column(
        SmallInteger, ForeignKey("categories.id", ondelete="CASCADE"), nullable=True
    )
    sdg_number: Mapped[int | None] = mapped_column(
        SmallInteger, ForeignKey("sdgs.number", ondelete="CASCADE"), nullable=True
    )

    # Quota
    max_count: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=15)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
        onupdate=datetime.utcnow,
    )
