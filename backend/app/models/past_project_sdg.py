"""
IdeaScope – Association table for PastProject ↔ SDG many-to-many.
Owner: Member 3 (Sarmad Arshad)

Table: past_project_sdgs
Links historical projects to their SDGs with source tracking.
"""

from __future__ import annotations

from sqlalchemy import BigInteger, Column, ForeignKey, SmallInteger, Table, Text

from app.models.base import Base

# Many-to-many association table with source column
past_project_sdgs = Table(
    "past_project_sdgs",
    Base.metadata,
    Column(
        "past_project_id",
        BigInteger,
        ForeignKey("past_projects.id", ondelete="CASCADE"),
        primary_key=True,
        nullable=False,
    ),
    Column(
        "sdg_number",
        SmallInteger,
        ForeignKey("sdgs.number", ondelete="CASCADE"),
        primary_key=True,
        nullable=False,
    ),
    Column(
        "source",
        Text,
        nullable=False,
        default="file",
    ),  # 'file', 'claude', 'admin'
)
