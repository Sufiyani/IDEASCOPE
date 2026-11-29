"""M3 module tables

Revision ID: 0004
Revises: 0003
Create Date: 2025-01-28 00:00:00.000000

Owner: Member 3 (Sarmad Arshad)
Tables: import_batches, past_projects, past_project_sdgs, proposals, documents,
        final_scopes, final_scope_sdgs, quotas, settings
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
    # 1. import_batches (must be first, referenced by past_projects)
    op.create_table(
        "import_batches",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("file_name", sa.Text(), nullable=False),
        sa.Column("batch", sa.Text(), nullable=True),
        sa.Column("column_mapping", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("total_rows", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("created_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("duplicate_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("failed_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column(
            "status", sa.Text(), nullable=False, server_default=sa.text("'processing'")
        ),
        sa.Column("uploaded_by", sa.BigInteger(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(["uploaded_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_import_batches_created_at", "import_batches", ["created_at"], unique=False
    )

    # 2. past_projects (27 columns, design v1.1 section 4.7)
    op.create_table(
        "past_projects",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("import_batch_id", sa.BigInteger(), nullable=True),
        sa.Column("ref_code", sa.Text(), nullable=True),
        sa.Column("batch", sa.Text(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("project_type", sa.Text(), nullable=True),
        sa.Column("abstract", sa.Text(), nullable=False),
        sa.Column("abstract_words", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("content_hash", sa.Text(), nullable=False),
        sa.Column("source_rows", postgresql.ARRAY(sa.Integer()), nullable=True),
        sa.Column("sdg_raw", sa.Text(), nullable=True),
        sa.Column("supervisor", sa.Text(), nullable=True),
        sa.Column("primary_category_id", sa.SmallInteger(), nullable=True),
        sa.Column("secondary_category_id", sa.SmallInteger(), nullable=True),
        sa.Column(
            "status", sa.Text(), nullable=False, server_default=sa.text("'pending'")
        ),
        sa.Column("needs_review", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("duplicate_of_id", sa.BigInteger(), nullable=True),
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
        sa.ForeignKeyConstraint(["import_batch_id"], ["import_batches.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["primary_category_id"], ["categories.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["secondary_category_id"], ["categories.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["duplicate_of_id"], ["past_projects.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("ref_code", name="uq_past_projects_ref_code"),
    )
    op.create_index("ix_past_projects_batch", "past_projects", ["batch"], unique=False)
    op.create_index(
        "ix_past_projects_content_hash", "past_projects", ["content_hash"], unique=False
    )
    op.create_index("ix_past_projects_status", "past_projects", ["status"], unique=False)

    # 3. past_project_sdgs (association table with source)
    op.create_table(
        "past_project_sdgs",
        sa.Column("past_project_id", sa.BigInteger(), nullable=False),
        sa.Column("sdg_number", sa.SmallInteger(), nullable=False),
        sa.Column("source", sa.Text(), nullable=False, server_default=sa.text("'file'")),
        sa.ForeignKeyConstraint(
            ["past_project_id"], ["past_projects.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["sdg_number"], ["sdgs.number"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("past_project_id", "sdg_number"),
    )

    # 4. proposals (design columns, no AI fields)
    op.create_table(
        "proposals",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("group_id", sa.BigInteger(), nullable=False),
        sa.Column("year", sa.SmallInteger(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("project_type", sa.Text(), nullable=True),
        sa.Column("form_data", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("idea_document_id", sa.BigInteger(), nullable=True),
        sa.Column("idea_text", sa.Text(), nullable=True),
        sa.Column("status", sa.Text(), nullable=False, server_default=sa.text("'draft'")),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", sa.BigInteger(), nullable=False),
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
        sa.ForeignKeyConstraint(["group_id"], ["groups.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_proposals_group_id", "proposals", ["group_id"], unique=False)
    op.create_index("ix_proposals_status", "proposals", ["status"], unique=False)
    op.create_index("ix_proposals_created_by", "proposals", ["created_by"], unique=False)

    # 5. documents (must come after proposals for FK)
    op.create_table(
        "documents",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("group_id", sa.BigInteger(), nullable=False),
        sa.Column("proposal_id", sa.BigInteger(), nullable=True),
        sa.Column("type", sa.Text(), nullable=False),
        sa.Column("version", sa.SmallInteger(), nullable=False),
        sa.Column("format", sa.Text(), nullable=False),
        sa.Column("file_path", sa.Text(), nullable=False),
        sa.Column("file_name", sa.Text(), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("created_by", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(["group_id"], ["groups.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["proposal_id"], ["proposals.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_documents_group_id", "documents", ["group_id"], unique=False)
    op.create_index("ix_documents_proposal_id", "documents", ["proposal_id"], unique=False)

    # Now add FK to proposals.idea_document_id (after documents table exists)
    op.create_foreign_key(
        "fk_proposals_idea_document_id",
        "proposals",
        "documents",
        ["idea_document_id"],
        ["id"],
        ondelete="SET NULL",
    )

    # 6. final_scopes
    op.create_table(
        "final_scopes",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("proposal_id", sa.BigInteger(), nullable=False),
        sa.Column("primary_category_id", sa.SmallInteger(), nullable=False),
        sa.Column("secondary_category_id", sa.SmallInteger(), nullable=True),
        sa.Column(
            "features",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column(
            "confirmed_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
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
        sa.ForeignKeyConstraint(["proposal_id"], ["proposals.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["primary_category_id"], ["categories.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["secondary_category_id"], ["categories.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("proposal_id", name="uq_final_scopes_proposal_id"),
    )

    # 7. final_scope_sdgs
    op.create_table(
        "final_scope_sdgs",
        sa.Column("final_scope_id", sa.BigInteger(), nullable=False),
        sa.Column("sdg_number", sa.SmallInteger(), nullable=False),
        sa.ForeignKeyConstraint(["final_scope_id"], ["final_scopes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["sdg_number"], ["sdgs.number"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("final_scope_id", "sdg_number"),
    )

    # 8. quotas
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
        sa.UniqueConstraint(
            "entity_type", "entity_id", "period", name="uq_quotas_entity_period"
        ),
    )
    op.create_index(
        "ix_quotas_entity", "quotas", ["entity_type", "entity_id"], unique=False
    )

    # 9. settings
    op.create_table(
        "settings",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("key", sa.Text(), nullable=False),
        sa.Column("value", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("updated_by", sa.BigInteger(), nullable=True),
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
        sa.ForeignKeyConstraint(["updated_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("key", name="uq_settings_key"),
    )


def downgrade() -> None:
    # Drop in reverse order (respect FK dependencies)
    op.drop_table("settings")
    op.drop_table("quotas")
    op.drop_table("final_scope_sdgs")
    op.drop_table("final_scopes")

    # Drop FK from proposals before dropping documents
    op.drop_constraint("fk_proposals_idea_document_id", "proposals", type_="foreignkey")
    op.drop_index("ix_documents_proposal_id", table_name="documents")
    op.drop_table("documents")

    op.drop_index("ix_proposals_created_by", table_name="proposals")
    op.drop_index("ix_proposals_status", table_name="proposals")
    op.drop_index("ix_proposals_group_id", table_name="proposals")
    op.drop_table("proposals")

    op.drop_table("past_project_sdgs")
    op.drop_index("ix_past_projects_status", table_name="past_projects")
    op.drop_index("ix_past_projects_content_hash", table_name="past_projects")
    op.drop_index("ix_past_projects_batch", table_name="past_projects")
    op.drop_table("past_projects")

    op.drop_index("ix_import_batches_created_at", table_name="import_batches")
    op.drop_table("import_batches")
