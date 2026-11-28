"""
IdeaScope – ImportBatch model.
Owner: Member 3 (Sarmad Arshad)

Table: import_batches
Tracks each Excel/CSV bulk import with counts and status.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    SmallInteger,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class ImportBatch(Base):
    __tablename__ = "import_batches"

    __table_args__ = (
        CheckConstraint(
            "status IN ('queued', 'processing', 'done', 'failed')",
            name="ck_import_batches_status",
        ),
        Index("ix_import_batches_imported_by", "imported_by"),
        Index("ix_import_batches_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    filename: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="queued")
    total_rows: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    inserted: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    duplicates: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    failed: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    imported_by: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
