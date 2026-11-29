"""
IdeaScope – Quota model for AI usage tracking.
Owner: Member 3 (Sarmad Arshad)

Table: quotas
Tracks AI API usage limits per entity (user/group/global).
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Integer, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Quota(Base):
    """AI usage quota tracking for users, groups, or global limits."""

    __tablename__ = "quotas"

    __table_args__ = (
        UniqueConstraint("entity_type", "entity_id", "period", name="uq_quotas_entity_period"),
    )

    # Primary key
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)

    # Entity tracking
    entity_type: Mapped[str] = mapped_column(Text, nullable=False)  # 'user','group','global'
    entity_id: Mapped[int | None] = mapped_column(
        BigInteger, nullable=True
    )  # user_id or group_id (NULL for global)

    # Time period
    period: Mapped[str] = mapped_column(Text, nullable=False)  # 'daily','weekly','monthly'

    # Limits and usage
    limit_requests: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    used_requests: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    limit_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    used_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Timestamps
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
        onupdate=datetime.utcnow,
    )
