"""
IdeaScope – FinalScope model.
Owner: Member 3 (Sarmad Arshad)

Table: final_scopes
Confirmed project scope after student reviews the readiness report.
One per proposal. Linked to category, SDGs (via final_scope_sdgs).
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Index,
    SmallInteger,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class FinalScope(Base):
    __tablename__ = "final_scopes"

    __table_args__ = (
        UniqueConstraint("proposal_id", name="uq_final_scopes_proposal_id"),
        Index("ix_final_scopes_category_id", "category_id"),
        Index("ix_final_scopes_year", "year"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    proposal_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("proposals.id", ondelete="CASCADE"), nullable=False
    )
    # Confirmed scope
    final_title: Mapped[str] = mapped_column(Text, nullable=False)
    final_objectives: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    final_features: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    category_id: Mapped[int] = mapped_column(
        SmallInteger, ForeignKey("categories.id"), nullable=False
    )
    year: Mapped[int] = mapped_column(SmallInteger, nullable=False)  # academic year
    # Timestamps
    confirmed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


# ──────────────────────────────────────────────────────────────────────────────
# Association table: final_scope_sdgs (many-to-many)
# ──────────────────────────────────────────────────────────────────────────────
class FinalScopeSDG(Base):
    __tablename__ = "final_scope_sdgs"

    __table_args__ = (
        Index("ix_final_scope_sdgs_final_scope_id", "final_scope_id"),
        Index("ix_final_scope_sdgs_sdg_number", "sdg_number"),
    )

    final_scope_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("final_scopes.id", ondelete="CASCADE"), primary_key=True
    )
    sdg_number: Mapped[int] = mapped_column(
        SmallInteger, ForeignKey("sdgs.number"), primary_key=True
    )
