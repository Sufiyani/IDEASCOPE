"""
IdeaScope – Document model.
Owner: Member 3 (Sarmad Arshad)

Table: documents
Stores uploaded file metadata + extracted text.
Linked to proposals (student idea uploads).
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, Integer, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Document(Base):
    __tablename__ = "documents"

    __table_args__ = (Index("ix_documents_proposal_id", "proposal_id"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    proposal_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("proposals.id", ondelete="CASCADE"), nullable=False
    )
    # File storage
    filename: Mapped[str] = mapped_column(Text, nullable=False)  # original filename (sanitized)
    file_path: Mapped[str] = mapped_column(Text, nullable=False)  # relative path in upload_dir
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)  # bytes
    mime_type: Mapped[str] = mapped_column(Text, nullable=False)  # e.g., application/pdf
    # Extracted content
    extracted_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    extraction_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Timestamps
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
