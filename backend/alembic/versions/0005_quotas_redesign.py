"""Redesign quotas table for category/SDG-based limits

Revision ID: 0005
Revises: 0004
Create Date: 2025-01-28 12:00:00.000000

Owner: Member 3 (Sarmad Arshad)

Replaces API request/token limits (entity_type, period, etc.) with
per-year, per-category/SDG quota model for acceptance limits.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Drop old quotas, create new schema, seed defaults."""
    # Drop old quotas table if it exists
    op.drop_table("quotas")

    # Create new quotas table
    op.create_table(
        "quotas",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("year", sa.SmallInteger(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),  # 'category' or 'sdg'
        sa.Column("category_id", sa.SmallInteger(), nullable=True),
        sa.Column("sdg_number", sa.SmallInteger(), nullable=True),
        sa.Column("max_count", sa.SmallInteger(), nullable=False, server_default=sa.text("15")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(["category_id"], ["categories.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["sdg_number"], ["sdgs.number"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "year", "kind", "category_id", "sdg_number", name="uq_quotas_year_kind_entity"
        ),
    )
    op.create_index("ix_quotas_year", "quotas", ["year"], unique=False)
    op.create_index("ix_quotas_kind", "quotas", ["kind"], unique=False)

    # Seed default quotas for current year (2025) and categories/SDGs
    op.execute(
        """
        INSERT INTO quotas (year, kind, category_id, sdg_number, max_count, created_at, updated_at)
        SELECT 2025, 'category', id, NULL, 15, now(), now()
        FROM categories
        ON CONFLICT DO NOTHING;
        """
    )

    op.execute(
        """
        INSERT INTO quotas (year, kind, category_id, sdg_number, max_count, created_at, updated_at)
        SELECT 2025, 'sdg', NULL, number, 15, now(), now()
        FROM sdgs
        ON CONFLICT DO NOTHING;
        """
    )


def downgrade() -> None:
    """Drop new quotas, restore old schema (error if quotas_old doesn't exist)."""
    op.drop_table("quotas")

    # Recreate old quotas table from 0004
    op.create_table(
        "quotas",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("entity_type", sa.Text(), nullable=False),
        sa.Column("entity_id", sa.BigInteger(), nullable=True),
        sa.Column("period", sa.Text(), nullable=False),
        sa.Column("limit_requests", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("used_requests", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("limit_tokens", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("used_tokens", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("entity_type", "entity_id", "period", name="uq_quotas_entity_period"),
    )
