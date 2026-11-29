"""
IdeaScope – Document model for proposal/group attachments.
Owner: Member 3 (Sarmad Arshad)

Table: documents (Design v1.1 section 4.12)
Stores uploaded files for groups and proposals.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, ForeignKey, Integer, SmallInteger, Text, DateTime, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.group import Group
    from app.models.proposal import Proposal
    from app.models.user import User


class Document(Base):
    """Uploaded document for a group or proposal."""

    __tablename__ = "documents"

    # Primary key
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)

    # Foreign keys
    group_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("groups.id", ondelete="CASCADE"), nullable=False
    )
    proposal_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("proposals.id", ondelete="CASCADE"), nullable=True
    )

    # Document metadata
    type: Mapped[str] = mapped_column(
        Text, nullable=False
    )  # 'idea_file','proposal','srs','sdd','report'
    version: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    format: Mapped[str] = mapped_column(Text, nullable=False)  # 'pdf','docx','txt'
    file_path: Mapped[str] = mapped_column(Text, nullable=False)
    file_name: Mapped[str] = mapped_column(Text, nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)

    # Tracking
    created_by: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    # Relationships
    group: Mapped["Group"] = relationship("Group")
    proposal: Mapped["Proposal | None"] = relationship(
        "Proposal", foreign_keys=[proposal_id], back_populates="documents"
    )
    created_by_user: Mapped["User"] = relationship("User")
