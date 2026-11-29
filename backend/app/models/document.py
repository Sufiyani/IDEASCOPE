"""
IdeaScope – Document model for proposal attachments.
Owner: Member 3 (Sarmad Arshad)

Table: documents
Stores uploaded files for proposals (abstracts, supplementary docs).
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import text, BigInteger, ForeignKey, Integer, Text, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.proposal import Proposal
    from app.models.user import User


class Document(Base):
    """Uploaded document for a proposal."""

    __tablename__ = "documents"

    # Primary key
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)

    # Foreign keys
    proposal_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("proposals.id", ondelete="CASCADE"), nullable=False
    )

    # File metadata
    file_name: Mapped[str] = mapped_column(Text, nullable=False)
    file_path: Mapped[str] = mapped_column(Text, nullable=False)  # S3/disk path
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    mime_type: Mapped[str] = mapped_column(Text, nullable=False)

    # Document type
    doc_type: Mapped[str] = mapped_column(
        Text, nullable=False
    )  # 'abstract','supplementary','other'

    # Extracted content (optional)
    extracted_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Tracking
    uploaded_by: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    # Relationships
    proposal: Mapped["Proposal"] = relationship(
        "Proposal", foreign_keys=[proposal_id], back_populates="documents"
    )
    uploaded_by_user: Mapped["User"] = relationship("User")
