"""
IdeaScope – ImportBatch model for Excel import tracking.
Owner: Member 3 (Sarmad Arshad)

Table: import_batches
Tracks Excel file imports for past projects.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import text, BigInteger, ForeignKey, Integer, SmallInteger, Text, DateTime
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.past_project import PastProject
    from app.models.user import User


class ImportBatch(Base):
    """Tracks Excel file imports for past FYP projects."""

    __tablename__ = "import_batches"

    # Primary key
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)

    # File metadata
    file_name: Mapped[str] = mapped_column(Text, nullable=False)
    batch: Mapped[str | None] = mapped_column(Text, nullable=True)  # e.g. "2022F", "2023S"

    # Import configuration
    column_mapping: Mapped[dict | None] = mapped_column(
        JSONB, nullable=True
    )  # Maps Excel columns to fields

    # Statistics
    total_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duplicate_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Processing status
    status: Mapped[str] = mapped_column(
        Text, nullable=False, default="processing"
    )  # 'processing','completed','failed'

    # Tracking
    uploaded_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    # Relationships
    uploaded_by_user: Mapped["User | None"] = relationship("User")
    past_projects: Mapped[list["PastProject"]] = relationship(
        "PastProject", back_populates="import_batch"
    )
