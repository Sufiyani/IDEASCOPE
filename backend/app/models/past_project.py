"""
IdeaScope – PastProject model for historical FYP data.
Owner: Member 3 (Sarmad Arshad)

Table: past_projects
27 columns according to Database Design v1.1, section 4.7
AI columns (extracted, problem, method, search_vector, embeddings) will be added by M1.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    ARRAY,
    BigInteger,
    Boolean,
    Computed,
    DateTime,
    ForeignKey,
    Integer,
    SmallInteger,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.category import Category
    from app.models.import_batch import ImportBatch
    from app.models.sdg import SDG


class PastProject(Base):
    """Historical FYP projects for similarity comparison and suggestions."""

    __tablename__ = "past_projects"

    __table_args__ = (UniqueConstraint("ref_code", name="uq_past_projects_ref_code"),)

    # Primary key
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)

    # Import tracking
    import_batch_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("import_batches.id", ondelete="SET NULL"), nullable=True
    )

    # Basic metadata
    ref_code: Mapped[str | None] = mapped_column(Text, nullable=True, unique=True)
    batch: Mapped[str] = mapped_column(Text, nullable=False)  # e.g. "2022F"
    title: Mapped[str] = mapped_column(Text, nullable=False)
    project_type: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )  # 'research','product_service','both','unclear'
    abstract: Mapped[str] = mapped_column(Text, nullable=False)
    abstract_words: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Deduplication
    content_hash: Mapped[str] = mapped_column(Text, nullable=False)
    source_rows: Mapped[list[int] | None] = mapped_column(
        ARRAY(Integer), nullable=True
    )  # Excel row numbers

    # Raw data from import
    sdg_raw: Mapped[str | None] = mapped_column(Text, nullable=True)
    supervisor: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Categories (FK to M2's categories table)
    primary_category_id: Mapped[int | None] = mapped_column(
        SmallInteger, ForeignKey("categories.id", ondelete="SET NULL"), nullable=True
    )
    secondary_category_id: Mapped[int | None] = mapped_column(
        SmallInteger, ForeignKey("categories.id", ondelete="SET NULL"), nullable=True
    )

    # Processing status
    status: Mapped[str] = mapped_column(
        Text, nullable=False, default="pending"
    )  # 'pending','processing','completed','review_required','failed'
    needs_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # hidden: kept in the database but left out of the AI comparison (whole-batch switch)
    hidden: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    duplicate_of_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("past_projects.id", ondelete="SET NULL"), nullable=True
    )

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

    # ── AI columns (Member 1, migration 0005) ─────────────────────────────────
    # Filled by the process_abstract job: Claude's extraction and the embeddings.
    # emb_abstract embeds the search text (title + problem + method + users + core
    # features), the same text the hybrid search ranks.
    extracted: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    problem: Mapped[str | None] = mapped_column(Text, nullable=True)
    method: Mapped[str | None] = mapped_column(Text, nullable=True)
    search_vector: Mapped[str | None] = mapped_column(
        TSVECTOR,
        Computed("to_tsvector('english', coalesce(title, '') || ' ' || coalesce(abstract, ''))"),
        nullable=True,
    )
    emb_abstract: Mapped[list[float] | None] = mapped_column(Vector(1024), nullable=True)
    emb_problem: Mapped[list[float] | None] = mapped_column(Vector(1024), nullable=True)
    emb_method: Mapped[list[float] | None] = mapped_column(Vector(1024), nullable=True)

    # Relationships
    import_batch: Mapped[ImportBatch | None] = relationship(
        "ImportBatch", back_populates="past_projects"
    )
    primary_category: Mapped[Category | None] = relationship(
        "Category", foreign_keys=[primary_category_id]
    )
    secondary_category: Mapped[Category | None] = relationship(
        "Category", foreign_keys=[secondary_category_id]
    )
    duplicate_of: Mapped[PastProject | None] = relationship(
        "PastProject", remote_side=[id], foreign_keys=[duplicate_of_id]
    )
    sdgs: Mapped[list[SDG]] = relationship(
        "SDG", secondary="past_project_sdgs", back_populates="past_projects"
    )

    # Note: AI columns will be added by M1 in a separate migration:
    # - extracted: BOOLEAN
    # - problem: TEXT
    # - method: TEXT
    # - search_vector: TSVECTOR with GIN index
    # - emb_abstract: VECTOR(768)
    # - emb_problem: VECTOR(768)
    # - emb_method: VECTOR(768)
