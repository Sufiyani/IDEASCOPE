"""AI tables and AI columns of past_projects (Member 1)

Revision ID: 0007
Revises: 0006
Create Date: 2026-11-30 00:00:00.000000

Database Design v1.1 sections 4.8 (AI columns), 4.10, 4.13, 4.14, 4.15, 4.25.
"""

from __future__ import annotations

import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR

from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels = None
depends_on = None

NOW = sa.text("now()")


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # ── AI columns of past_projects ─────────────────────────────────────────
    op.add_column("past_projects", sa.Column("extracted", JSONB, nullable=True))
    op.add_column("past_projects", sa.Column("problem", sa.Text, nullable=True))
    op.add_column("past_projects", sa.Column("method", sa.Text, nullable=True))
    op.add_column(
        "past_projects",
        sa.Column(
            "search_vector",
            TSVECTOR,
            sa.Computed(
                "to_tsvector('english', coalesce(title, '') || ' ' || coalesce(abstract, ''))",
                persisted=True,
            ),
            nullable=True,
        ),
    )
    for name in ("emb_abstract", "emb_problem", "emb_method"):
        op.add_column("past_projects", sa.Column(name, Vector(1024), nullable=True))
    op.create_index(
        "ix_past_projects_search_vector",
        "past_projects",
        ["search_vector"],
        postgresql_using="gin",
    )

    # ── past_project_features ───────────────────────────────────────────────
    op.create_table(
        "past_project_features",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "past_project_id",
            sa.BigInteger,
            sa.ForeignKey("past_projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("description", sa.Text),
        sa.Column("is_generic", sa.Boolean, nullable=False),
        sa.Column("evidence", sa.Text),
        sa.Column("embedding", Vector(1024)),
    )
    op.create_index(
        "ix_past_project_features_past_project_id", "past_project_features", ["past_project_id"]
    )

    # ── analyses ────────────────────────────────────────────────────────────
    op.create_table(
        "analyses",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "proposal_id",
            sa.BigInteger,
            sa.ForeignKey("proposals.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("job_id", sa.BigInteger, sa.ForeignKey("jobs.id")),
        sa.Column("idea_profile", JSONB, nullable=False),
        sa.Column("emb_idea", Vector(1024)),
        sa.Column("emb_problem", Vector(1024)),
        sa.Column("emb_method", Vector(1024)),
        sa.Column("score", sa.Numeric(5, 2), nullable=False),
        sa.Column("band", sa.Text, nullable=False),
        sa.Column("no_similar_project", sa.Boolean, nullable=False),
        sa.Column("primary_category_id", sa.SmallInteger, sa.ForeignKey("categories.id")),
        sa.Column("secondary_category_id", sa.SmallInteger, sa.ForeignKey("categories.id")),
        sa.Column("sdgs", JSONB, nullable=False),
        sa.Column("category_reason", sa.Text),
        sa.Column("quota_status", JSONB, nullable=False),
        sa.Column("batch_similar", JSONB),
        sa.Column("report", JSONB, nullable=False),
        sa.Column("is_latest", sa.Boolean, nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
        sa.CheckConstraint("band IN ('safe', 'warning', 'high_risk')", name="ck_analyses_band"),
        sa.CheckConstraint("score >= 0 AND score <= 100", name="ck_analyses_score"),
    )
    op.create_index("ix_analyses_proposal_id", "analyses", ["proposal_id"])
    # at most one latest analysis per proposal
    op.create_index(
        "ux_analyses_latest",
        "analyses",
        ["proposal_id"],
        unique=True,
        postgresql_where=sa.text("is_latest"),
    )

    # ── similar_matches ─────────────────────────────────────────────────────
    op.create_table(
        "similar_matches",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "analysis_id",
            sa.BigInteger,
            sa.ForeignKey("analyses.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("match_type", sa.Text, nullable=False, server_default="past_project"),
        sa.Column(
            "past_project_id",
            sa.BigInteger,
            sa.ForeignKey("past_projects.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "other_proposal_id", sa.BigInteger, sa.ForeignKey("proposals.id", ondelete="SET NULL")
        ),
        sa.Column("rank", sa.SmallInteger, nullable=False),
        sa.Column("cosine", sa.Numeric(5, 4)),
        sa.Column("score", sa.Numeric(5, 2)),
        sa.Column("band", sa.Text),
        sa.Column("score_breakdown", JSONB, nullable=False, server_default="{}"),
        sa.Column("feature_matrix", JSONB, nullable=False, server_default="[]"),
        sa.CheckConstraint(
            "match_type IN ('past_project', 'same_batch')", name="ck_similar_matches_type"
        ),
    )
    op.create_index("ix_similar_matches_analysis_id", "similar_matches", ["analysis_id"])

    # ── suggestions ─────────────────────────────────────────────────────────
    op.create_table(
        "suggestions",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "analysis_id",
            sa.BigInteger,
            sa.ForeignKey("analyses.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("title", sa.Text, nullable=False),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("reason", sa.Text, nullable=False),
        sa.Column("related_feature", sa.Text),
        sa.Column("difficulty", sa.Text, nullable=False),
        sa.Column("resources", JSONB, nullable=False, server_default="[]"),
        sa.Column("risk", sa.Text),
        sa.Column("source", sa.Text, nullable=False, server_default="ai"),
        sa.Column("shown", sa.Boolean, nullable=False, server_default=sa.text("true")),
        sa.Column("overlaps_with", sa.Text),
        sa.Column("status", sa.Text, nullable=False, server_default="pending"),
        sa.Column("modified_text", sa.Text),
        sa.Column("decided_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint(
            "kind IN ('strengthen', 'new_feature', 'differentiate')", name="ck_suggestions_kind"
        ),
        sa.CheckConstraint("difficulty IN ('easy', 'medium', 'hard')", name="ck_suggestions_diff"),
        sa.CheckConstraint("source IN ('gap', 'paper', 'ai')", name="ck_suggestions_source"),
        sa.CheckConstraint(
            "status IN ('pending', 'accepted', 'rejected', 'modified')",
            name="ck_suggestions_status",
        ),
    )
    op.create_index("ix_suggestions_analysis_id", "suggestions", ["analysis_id"])

    # ── llm_usage ───────────────────────────────────────────────────────────
    op.create_table(
        "llm_usage",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("job_id", sa.BigInteger, sa.ForeignKey("jobs.id", ondelete="SET NULL")),
        sa.Column("task", sa.Text, nullable=False),
        sa.Column("model", sa.Text, nullable=False),
        sa.Column("input_tokens", sa.Integer, nullable=False),
        sa.Column("output_tokens", sa.Integer, nullable=False),
        sa.Column("attempts", sa.SmallInteger, nullable=False, server_default="1"),
        sa.Column("success", sa.Boolean, nullable=False),
        sa.Column("cost", sa.Numeric(10, 6), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
    )
    op.create_index("ix_llm_usage_job_id", "llm_usage", ["job_id"])


def downgrade() -> None:
    # children first, then parents
    op.drop_table("llm_usage")
    op.drop_table("suggestions")
    op.drop_table("similar_matches")
    op.drop_table("analyses")
    op.drop_table("past_project_features")
    op.drop_index("ix_past_projects_search_vector", table_name="past_projects")
    for name in ("emb_method", "emb_problem", "emb_abstract", "search_vector", "method",
                 "problem", "extracted"):  # fmt: skip
        op.drop_column("past_projects", name)
