"""
IdeaScope – PastProject model.
Owner: Member 3 (Sarmad Arshad) — NON-AI columns only
       Member 1 (M Naqi Rahmani) — AI columns (embeddings, extracted fields)

Table: past_projects
Stores SSUET past FYP projects for comparison.

Association table: past_project_sdgs (many-to-many with sdgs)
NOTE: past_project_sdgs has no assigned owner yet. Flagged for agreement.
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

# ══════════════════════════════════════════════════════════════════════════════
# ⚠️  PLACEHOLDER COMMENTS FOR M1 (Member 1) AI COLUMNS
# ══════════════════════════════════════════════════════════════════════════════
# M1 will add these columns to this model:
#
# - title_embedding: Mapped[Any | None] = mapped_column(Vector(1024), nullable=True)
# - abstract_embedding: Mapped[Any | None] = mapped_column(Vector(1024), nullable=True)
# - extracted_title: Mapped[str | None] = mapped_column(Text, nullable=True)
# - extracted_abstract: Mapped[str | None] = mapped_column(Text, nullable=True)
# - extracted_objectives: Mapped[Any | None] = mapped_column(JSONB, nullable=True)
# - extracted_features: Mapped[Any | None] = mapped_column(JSONB, nullable=True)
# - extracted_category_id: Mapped[int | None] = mapped_column(
#       SmallInteger, ForeignKey("categories.id"), nullable=True
#   )
# - extraction_done: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
# - extraction_error: Mapped[str | None] = mapped_column(Text, nullable=True)
#
# M1: Please coordinate with M3 before adding these columns.
# ══════════════════════════════════════════════════════════════════════════════


class PastProject(Base):
    __tablename__ = "past_projects"

    __table_args__ = (
        CheckConstraint("year >= 2000 AND year <= 2100", name="ck_past_projects_year"),
        Index("ix_past_projects_import_batch_id", "import_batch_id"),
        Index("ix_past_projects_category_id", "category_id"),
        Index("ix_past_projects_year", "year"),
        # M1 will add:
        # Index for vector similarity search on title_embedding
        # Index for vector similarity search on abstract_embedding
    )

    # ── M3 (Sarmad) columns ───────────────────────────────────────────────────
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    import_batch_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("import_batches.id"), nullable=True
    )
    # Raw data from Excel/manual entry
    raw_title: Mapped[str] = mapped_column(Text, nullable=False)
    raw_abstract: Mapped[str] = mapped_column(Text, nullable=False)
    year: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    category_id: Mapped[int | None] = mapped_column(
        SmallInteger, ForeignKey("categories.id"), nullable=True
    )
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    # ── M1 (Naqi) will add AI columns here ────────────────────────────────────
    # See placeholder comments above


# ──────────────────────────────────────────────────────────────────────────────
# Association table: past_project_sdgs
# ⚠️  OWNERSHIP: Not assigned yet. Needs agreement between M1 and M3.
#     Placing it here for now since it's related to past_projects.
# ──────────────────────────────────────────────────────────────────────────────
class PastProjectSDG(Base):
    __tablename__ = "past_project_sdgs"

    __table_args__ = (
        Index("ix_past_project_sdgs_past_project_id", "past_project_id"),
        Index("ix_past_project_sdgs_sdg_number", "sdg_number"),
    )

    past_project_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("past_projects.id", ondelete="CASCADE"), primary_key=True
    )
    sdg_number: Mapped[int] = mapped_column(
        SmallInteger, ForeignKey("sdgs.number"), primary_key=True
    )
