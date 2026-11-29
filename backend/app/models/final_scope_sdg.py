"""
IdeaScope – Association table for FinalScope ↔ SDG many-to-many.
Owner: Member 3 (Sarmad Arshad)

Table: final_scope_sdgs
Links approved proposal scopes to their SDGs.
"""

from __future__ import annotations

from sqlalchemy import BigInteger, Column, ForeignKey, SmallInteger, Table

from app.models.base import Base

# Many-to-many association table
final_scope_sdgs = Table(
    "final_scope_sdgs",
    Base.metadata,
    Column(
        "final_scope_id",
        BigInteger,
        ForeignKey("final_scopes.id", ondelete="CASCADE"),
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
)
