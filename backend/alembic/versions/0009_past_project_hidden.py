"""Hide a batch of past projects from the AI comparison (Member 1)

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-03 00:00:00.000000

The admin can hide a whole batch (for example a file uploaded by mistake) without
deleting it; hidden projects stay in the database but are not compared with new ideas.
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "past_projects",
        sa.Column("hidden", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )


def downgrade() -> None:
    op.drop_column("past_projects", "hidden")
