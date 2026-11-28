"""M3 Module - Ingestion, Proposals, Quotas, Settings

Revision ID: 0004
Revises: 0003
Create Date: 2026-11-28 00:00:00.000000

Owner: M3 (Sarmad Arshad)
Tables: documents, past_projects, past_project_features, proposals, 
        import_batches, final_scopes, quotas, settings, similar_matches, suggestions

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # ==================== IMPORT BATCHES TABLE ====================
    op.create_table(
        "import_batches",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("file_name", sa.Text(), nullable=False),
        sa.Column("file_path", sa.Text(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("total_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("processed_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("success_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("errors", postgresql.JSONB(), nullable=True),
        sa.Column("uploaded_by", sa.BigInteger(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "status IN ('pending','processing','completed','failed')",
            name="ck_import_batches_status",
        ),
        sa.ForeignKeyConstraint(["uploaded_by"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_import_batches_status", "import_batches", ["status"])
    op.create_index("ix_import_batches_uploaded_by", "import_batches", ["uploaded_by"])

    # ==================== PAST PROJECTS TABLE ====================
    op.create_table(
        "past_projects",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("import_batch_id", sa.BigInteger(), nullable=True),
        sa.Column("raw_title", sa.Text(), nullable=False),
        sa.Column("raw_abstract", sa.Text(), nullable=False),
        sa.Column("year", sa.SmallInteger(), nullable=False),
        sa.Column("category_id", sa.SmallInteger(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("year >= 2000 AND year <= 2100", name="ck_past_projects_year"),
        sa.ForeignKeyConstraint(["import_batch_id"], ["import_batches.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["category_id"], ["categories.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_past_projects_import_batch_id", "past_projects", ["import_batch_id"])
    op.create_index("ix_past_projects_category_id", "past_projects", ["category_id"])
    op.create_index("ix_past_projects_year", "past_projects", ["year"])

    # ==================== PAST PROJECT SDGs TABLE (M2-M3 Association) ====================
    op.create_table(
        "past_project_sdgs",
        sa.Column("past_project_id", sa.BigInteger(), nullable=False),
        sa.Column("sdg_number", sa.SmallInteger(), nullable=False),
        sa.ForeignKeyConstraint(["past_project_id"], ["past_projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["sdg_number"], ["sdgs.number"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("past_project_id", "sdg_number"),
    )
    op.create_index("ix_past_project_sdgs_past_project_id", "past_project_sdgs", ["past_project_id"])
    op.create_index("ix_past_project_sdgs_sdg_number", "past_project_sdgs", ["sdg_number"])

    # ==================== PROPOSALS TABLE ====================
    op.create_table(
        "proposals",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("group_id", sa.BigInteger(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("abstract", sa.Text(), nullable=False),
        sa.Column("category_id", sa.Integer(), nullable=True),
        sa.Column("sdgs", postgresql.ARRAY(sa.Integer()), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="draft"),
        sa.Column("submission_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approval_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("embedding", postgresql.ARRAY(sa.Float()), nullable=True),
        sa.Column("ai_summary", sa.Text(), nullable=True),
        sa.Column("ai_keywords", postgresql.ARRAY(sa.Text()), nullable=True),
        sa.Column("ai_suggested_category", sa.Integer(), nullable=True),
        sa.Column("ai_suggested_sdgs", postgresql.ARRAY(sa.Integer()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "status IN ('draft','submitted','under_review','approved','rejected','revision_requested')",
            name="ck_proposals_status",
        ),
        sa.ForeignKeyConstraint(["group_id"], ["groups.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["category_id"], ["categories.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_proposals_group_id", "proposals", ["group_id"])
    op.create_index("ix_proposals_status", "proposals", ["status"])
    op.create_index("ix_proposals_category_id", "proposals", ["category_id"])

    # ==================== DOCUMENTS TABLE ====================
    op.create_table(
        "documents",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("proposal_id", sa.BigInteger(), nullable=False),
        sa.Column("file_path", sa.Text(), nullable=False),
        sa.Column("file_name", sa.Text(), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("mime_type", sa.Text(), nullable=True),
        sa.Column("uploaded_by", sa.BigInteger(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["proposal_id"], ["proposals.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["uploaded_by"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_documents_proposal_id", "documents", ["proposal_id"])
    op.create_index("ix_documents_uploaded_by", "documents", ["uploaded_by"])

    # ==================== FINAL SCOPES TABLE ====================
    op.create_table(
        "final_scopes",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("proposal_id", sa.BigInteger(), nullable=False),
        sa.Column("final_title", sa.Text(), nullable=False),
        sa.Column("final_objectives", postgresql.JSONB(), nullable=False),
        sa.Column("final_features", postgresql.JSONB(), nullable=False),
        sa.Column("category_id", sa.SmallInteger(), nullable=False),
        sa.Column("year", sa.SmallInteger(), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["proposal_id"], ["proposals.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["category_id"], ["categories.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("proposal_id", name="uq_final_scopes_proposal_id"),
    )
    op.create_index("ix_final_scopes_category_id", "final_scopes", ["category_id"])
    op.create_index("ix_final_scopes_year", "final_scopes", ["year"])

    # ==================== FINAL SCOPE SDGs TABLE (M2-M3 Association) ====================
    op.create_table(
        "final_scope_sdgs",
        sa.Column("final_scope_id", sa.BigInteger(), nullable=False),
        sa.Column("sdg_number", sa.SmallInteger(), nullable=False),
        sa.ForeignKeyConstraint(["final_scope_id"], ["final_scopes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["sdg_number"], ["sdgs.number"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("final_scope_id", "sdg_number"),
    )
    op.create_index("ix_final_scope_sdgs_final_scope_id", "final_scope_sdgs", ["final_scope_id"])
    op.create_index("ix_final_scope_sdgs_sdg_number", "final_scope_sdgs", ["sdg_number"])

    # ==================== QUOTAS TABLE ====================
    op.create_table(
        "quotas",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("entity_type", sa.String(20), nullable=False),
        sa.Column("entity_id", sa.BigInteger(), nullable=True),
        sa.Column("quota_type", sa.String(50), nullable=False),
        sa.Column("limit_value", sa.Integer(), nullable=False),
        sa.Column("current_usage", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("reset_period", sa.String(20), nullable=True),
        sa.Column("last_reset", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "entity_type IN ('system','group','user')",
            name="ck_quotas_entity_type",
        ),
        sa.CheckConstraint(
            "reset_period IN ('daily','weekly','monthly','yearly','never') OR reset_period IS NULL",
            name="ck_quotas_reset_period",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_quotas_entity_type_id", "quotas", ["entity_type", "entity_id"])
    op.create_index("ix_quotas_quota_type", "quotas", ["quota_type"])

    # ==================== SETTINGS TABLE ====================
    op.create_table(
        "settings",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("key", sa.String(100), nullable=False),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("value_type", sa.String(20), nullable=False, server_default="string"),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_public", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("updated_by", sa.BigInteger(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "value_type IN ('string','integer','float','boolean','json')",
            name="ck_settings_value_type",
        ),
        sa.ForeignKeyConstraint(["updated_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("key", name="uq_settings_key"),
    )
    op.create_index("ix_settings_key", "settings", ["key"])


def downgrade() -> None:
    # Drop in reverse order (child tables first)
    op.drop_index("ix_settings_key", table_name="settings")
    op.drop_table("settings")

    op.drop_index("ix_quotas_quota_type", table_name="quotas")
    op.drop_index("ix_quotas_entity_type_id", table_name="quotas")
    op.drop_table("quotas")

    op.drop_index("ix_final_scope_sdgs_sdg_number", table_name="final_scope_sdgs")
    op.drop_index("ix_final_scope_sdgs_final_scope_id", table_name="final_scope_sdgs")
    op.drop_table("final_scope_sdgs")

    op.drop_index("ix_final_scopes_year", table_name="final_scopes")
    op.drop_index("ix_final_scopes_category_id", table_name="final_scopes")
    op.drop_table("final_scopes")

    op.drop_index("ix_import_batches_uploaded_by", table_name="import_batches")
    op.drop_index("ix_import_batches_status", table_name="import_batches")
    op.drop_table("import_batches")

    op.drop_index("ix_proposals_category_id", table_name="proposals")
    op.drop_index("ix_proposals_status", table_name="proposals")
    op.drop_index("ix_proposals_group_id", table_name="proposals")
    op.drop_table("proposals")

    op.drop_index("ix_past_project_sdgs_sdg_number", table_name="past_project_sdgs")
    op.drop_index("ix_past_project_sdgs_past_project_id", table_name="past_project_sdgs")
    op.drop_table("past_project_sdgs")

    op.drop_index("ix_past_projects_year", table_name="past_projects")
    op.drop_index("ix_past_projects_category_id", table_name="past_projects")
    op.drop_index("ix_past_projects_import_batch_id", table_name="past_projects")
    op.drop_table("past_projects")

    op.drop_index("ix_documents_uploaded_by", table_name="documents")
    op.drop_index("ix_documents_proposal_id", table_name="documents")
    op.drop_table("documents")
