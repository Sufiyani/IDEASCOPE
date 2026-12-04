"""Committee decisions and the submitted version (Member 1, planned for Member 2)

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-04 00:00:00.000000

Every decision and every correction is a row; only one row per proposal is current.
proposals.submitted_version remembers which generated version was submitted.
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels = None
depends_on = None

DECISIONS = "('accepted', 'accepted_with_modifications', 'major_revision', 'disapproved')"


def upgrade() -> None:
    op.add_column("proposals", sa.Column("submitted_version", sa.SmallInteger(), nullable=True))
    op.create_table(
        "decisions",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "proposal_id",
            sa.BigInteger(),
            sa.ForeignKey("proposals.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("decision", sa.Text(), nullable=False),
        sa.Column("comments", sa.Text(), nullable=True),
        sa.Column("conditions", JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("version_reviewed", sa.SmallInteger(), nullable=True),
        sa.Column("is_current", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "corrects_id",
            sa.BigInteger(),
            sa.ForeignKey("decisions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("decided_by", sa.BigInteger(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(f"decision IN {DECISIONS}", name="ck_decisions_decision"),
    )
    op.create_index("ix_decisions_proposal_id", "decisions", ["proposal_id"])
    op.create_index(
        "uq_decisions_one_current",
        "decisions",
        ["proposal_id"],
        unique=True,
        postgresql_where=sa.text("is_current"),
    )


def downgrade() -> None:
    op.drop_index("uq_decisions_one_current", table_name="decisions")
    op.drop_index("ix_decisions_proposal_id", table_name="decisions")
    op.drop_table("decisions")
    op.drop_column("proposals", "submitted_version")
