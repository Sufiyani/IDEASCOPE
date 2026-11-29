"""
IdeaScope – Worker task handlers.
Owner: Member 3 (Sarmad Arshad)

Task handlers for background jobs:
- handle_import_file: Processes Excel file import batches
- handle_process_abstract: Extracts features from past project abstracts (placeholder for M1)
- handle_analyze_proposal: Analyzes proposals (placeholder for M1)
"""

from __future__ import annotations

import logging
from pathlib import Path

from sqlalchemy.orm import Session

from app.models.import_batch import ImportBatch
from app.models.job import Job
from app.models.proposal import Proposal

logger = logging.getLogger("ideascope.worker")


def handle_import_file(db: Session, job: Job) -> None:
    """
    Process an Excel file import job.

    Job flow:
    1. Fetch ImportBatch by job.target_id
    2. Read the uploaded file from batch.file_name (path)
    3. Call import_excel_file to insert projects
    4. For each NEW (non-duplicate) project, enqueue 'process_abstract' job
    5. Update batch status to 'completed' or 'failed'

    Args:
        db: SQLAlchemy session
        job: Job record with target_id = batch_id
    """
    from app.ingestion.excel_import import import_excel_file
    from app.worker.queue import enqueue_job

    batch_id = job.target_id
    batch = db.get(ImportBatch, batch_id)
    if not batch:
        job.error = "batch_not_found"
        return

    file_path = batch.file_name
    if not Path(file_path).exists():
        batch.status = "failed"
        job.error = "file_not_found"
        return

    try:
        result = import_excel_file(db, file_path, batch_id, job.created_by or 0)
        if result.errors:
            batch.status = "completed"  # Partial success
        else:
            batch.status = "completed"
        db.commit()
        logger.info(
            "Import batch %d: %d created, %d duplicates, %d failed",
            batch_id,
            result.created,
            result.duplicates,
            result.failed,
        )
    except Exception as exc:
        logger.error("Import batch %d failed: %s", batch_id, exc)
        batch.status = "failed"
        db.commit()
        raise


def handle_process_abstract(db: Session, job: Job) -> None:
    """
    Extract features from a past project abstract.

    Placeholder for M1 implementation.
    M1 will implement the actual AI pipeline to:
    - Extract problem, method, search vectors, embeddings
    - Update past_projects table with AI columns

    Args:
        db: SQLAlchemy session
        job: Job record with target_id = project_id
    """
    project_id = job.target_id
    logger.info("Processing abstract for project %d (placeholder)", project_id)
    # M1 will implement actual logic here
    pass


def handle_analyze_proposal(db: Session, job: Job) -> None:
    """
    Analyze a proposal and generate AI insights.

    Placeholder for M1 implementation.
    M1 will implement the actual AI pipeline to analyze proposal scope and
    generate suggestions for similar past projects.

    Args:
        db: SQLAlchemy session
        job: Job record with target_id = proposal_id
    """
    proposal_id = job.target_id
    proposal = db.get(Proposal, proposal_id)
    if not proposal:
        logger.warning("Proposal %d not found", proposal_id)
        return

    logger.info("Analyzing proposal %d (placeholder)", proposal_id)
    # M1 will implement actual logic here
    pass
