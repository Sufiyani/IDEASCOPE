"""
IdeaScope – Proposal model for student FYP proposals.
Owner: Member 3 (Sarmad Arshad)

Table: proposals
AI analysis results go in analyses, similar_matches, suggestions tables (M1).
Final SDGs go in final_scope_sdgs table.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, DateTime, ForeignKey, SmallInteger, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.document import Document
    from app.models.final_scope import FinalScope
    from app.models.group import Group
    from app.models.user import User


class Proposal(Base):
    """Student FYP proposal submission."""

    __tablename__ = "proposals"

    # Primary key
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)

    # Group and year
    group_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("groups.id", ondelete="CASCADE"), nullable=False
    )
    year: Mapped[int] = mapped_column(SmallInteger, nullable=False)

    # Basic info
    title: Mapped[str] = mapped_column(Text, nullable=False)
    project_type: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )  # 'research', 'product_service'

    # Form data from students
    form_data: Mapped[dict] = mapped_column(JSONB, nullable=False)

    # Idea document (optional uploaded file)
    idea_document_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("documents.id", ondelete="SET NULL"), nullable=True
    )
    idea_text: Mapped[str | None] = mapped_column(Text, nullable=True)  # the form's idea box

    # Which input the analysis reads: 'form' (title + idea text + form fields) or
    # 'upload' (report_text, the whole text of the uploaded idea file)
    input_mode: Mapped[str] = mapped_column(
        Text, nullable=False, default="form", server_default="form"
    )
    report_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    @property
    def report_words(self) -> int:
        return len((self.report_text or "").split())

    # Status workflow
    status: Mapped[str] = mapped_column(Text, nullable=False, default="draft")
    # Status values: draft, analyzing, analyzed, scope_confirmed, generating, generated,
    # submitted, accepted, accepted_with_modifications, major_revision, disapproved

    # Timestamps
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # the generated version the group submitted to the committee
    submitted_version: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    created_by: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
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
    group: Mapped[Group] = relationship("Group")
    idea_document: Mapped[Document | None] = relationship(
        "Document", foreign_keys=[idea_document_id]
    )
    created_by_user: Mapped[User] = relationship("User")
    final_scope: Mapped[FinalScope | None] = relationship(
        "FinalScope", back_populates="proposal", uselist=False
    )
    documents: Mapped[list[Document]] = relationship(
        "Document",
        foreign_keys="[Document.proposal_id]",
        back_populates="proposal",
        overlaps="idea_document",
    )

    # Note: AI analysis results are stored in separate tables (M1 owner):
    # - analyses table (AI profile, scoring, extracted features)
    # - similar_matches table (past project similarities)
    # - suggestions table (category/SDG suggestions)
    # - Final SDGs go in final_scope_sdgs table
