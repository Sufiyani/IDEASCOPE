"""Two ways to give the idea: upload a report, or fill in the form

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-14 00:00:00.000000

proposals.input_mode says which one the analysis reads: 'form' (title, idea text and
form fields) or 'upload' (the whole text of the uploaded report, kept in
proposals.report_text, so the form's idea box and the report never mix).
Proposals that already have an uploaded file start in 'upload' mode.
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "proposals",
        sa.Column("input_mode", sa.Text(), nullable=False, server_default="form"),
    )
    op.add_column("proposals", sa.Column("report_text", sa.Text(), nullable=True))
    op.create_check_constraint(
        "ck_proposals_input_mode", "proposals", "input_mode IN ('form', 'upload')"
    )
    # before this, an uploaded file's text was kept in idea_text
    op.execute(
        "UPDATE proposals SET input_mode = 'upload', report_text = idea_text "
        "WHERE idea_document_id IS NOT NULL"
    )


def downgrade() -> None:
    op.drop_constraint("ck_proposals_input_mode", "proposals", type_="check")
    op.drop_column("proposals", "report_text")
    op.drop_column("proposals", "input_mode")
