"""Add missing columns to final_scopes table

Revision ID: 0006
Revises: 0005
Create Date: 2025-01-28 12:30:00.000000

Owner: Member 3 (Sarmad Arshad)

Adds: version (SMALLINT), is_current (BOOLEAN), objectives (JSONB), confirmed_by (BIGINT FK→users)
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add new columns to final_scopes with safe defaults."""
    op.add_column(
        "final_scopes",
        sa.Column("version", sa.SmallInteger(), nullable=False, server_default=sa.text("1")),
    )
    op.add_column(
        "final_scopes",
        sa.Column("is_current", sa.Boolean(), nullable=False, server_default=sa.text("true")),
    )
    op.add_column(
        "final_scopes",
        sa.Column(
            "objectives",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )
    op.add_column(
        "final_scopes",
        sa.Column("confirmed_by", sa.BigInteger(), nullable=True),
    )
    
    # Add foreign key for confirmed_by
    op.create_foreign_key(
        "fk_final_scopes_confirmed_by",
        "final_scopes",
        "users",
        ["confirmed_by"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    """Remove the new columns."""
    op.drop_constraint("fk_final_scopes_confirmed_by", "final_scopes", type_="foreignkey")
    op.drop_column("final_scopes", "confirmed_by")
    op.drop_column("final_scopes", "objectives")
    op.drop_column("final_scopes", "is_current")
    op.drop_column("final_scopes", "version")
