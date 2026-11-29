"""
IdeaScope – FinalScope model for approved proposal scope.
Owner: Member 3 (Sarmad Arshad)

Table: final_scopes
Stores the approved scope after student confirms AI suggestions.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, SmallInteger, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.category import Category
    from app.models.proposal import Proposal
    from app.models.sdg import SDG
    from app.models.user import User


class FinalScope(Base):
    """Final approved scope for a proposal after student confirmation."""

    __tablename__ = "final_scopes"

    # Primary key (1-to-1 with proposal)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    proposal_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("proposals.id", ondelete="CASCADE"), nullable=False, unique=True
    )

    # Approved categories
    primary_category_id: Mapped[int] = mapped_column(
        SmallInteger, ForeignKey("categories.id", ondelete="RESTRICT"), nullable=False
    )
    secondary_category_id: Mapped[int | None] = mapped_column(
        SmallInteger, ForeignKey("categories.id", ondelete="RESTRICT"), nullable=True
    )

    # Features (confirmed by student)
    features: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)

    # Versioning and tracking
    version: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1)
    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    objectives: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    confirmed_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    # Metadata
    confirmed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
        onupdate=datetime.utcnow,
    )

    # Relationships
    proposal: Mapped[Proposal] = relationship("Proposal", back_populates="final_scope")
    primary_category: Mapped[Category] = relationship(
        "Category", foreign_keys=[primary_category_id]
    )
    secondary_category: Mapped[Category | None] = relationship(
        "Category", foreign_keys=[secondary_category_id]
    )
    confirmed_by_user: Mapped[User | None] = relationship("User")
    sdgs: Mapped[list[SDG]] = relationship(
        "SDG", secondary="final_scope_sdgs", back_populates="final_scopes"
    )
