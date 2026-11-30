"""Suggested defense questions on analyses (Member 1)

Revision ID: 0008
Revises: 0007
Create Date: 2026-11-30 00:00:00.000000

Made by the generate_proposal job; shown only to admins on the review page.
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("analyses", sa.Column("defense_questions", JSONB, nullable=True))
    op.add_column(
        "analyses", sa.Column("defense_generated_at", sa.DateTime(timezone=True), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("analyses", "defense_generated_at")
    op.drop_column("analyses", "defense_questions")
