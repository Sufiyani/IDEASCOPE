"""
IdeaScope – SDG model (17 UN Sustainable Development Goals).
Owner: Member 2 (Sufiyaan Imran)

Table: sdgs (2 columns)
number is SMALLINT 1..17, NOT auto-generated.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import SmallInteger, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.final_scope import FinalScope
    from app.models.past_project import PastProject


class SDG(Base):
    __tablename__ = "sdgs"

    __table_args__ = (UniqueConstraint("name", name="uq_sdgs_name"),)

    number: Mapped[int] = mapped_column(SmallInteger, primary_key=True, autoincrement=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)

    # Relationships (many-to-many)
    past_projects: Mapped[list["PastProject"]] = relationship(
        "PastProject", secondary="past_project_sdgs", back_populates="sdgs"
    )
    final_scopes: Mapped[list["FinalScope"]] = relationship(
        "FinalScope", secondary="final_scope_sdgs", back_populates="sdgs"
    )
