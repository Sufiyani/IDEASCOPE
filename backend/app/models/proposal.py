"""
IdeaScope – Proposal model.
Owner: Member 3 (Sarmad Arshad)

Table: proposals
Student FYP idea submission.
Linked to group, documents, and optionally final_scope.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Proposal(Base):
    __tablename__ = "proposals"

    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'analyzing', 'analyzed', 'finalized')",
            name="ck_proposals_status",
        ),
        Index("ix_proposals_group_id", "group_id"),
        Index("ix_proposals_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    group_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("groups.id"), nullable=False)
    # Student-provided data
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    objectives: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    features: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    # Workflow status
    status: Mapped[str] = mapped_column(Text, nullable=False, default="draft")
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
    analyzed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
