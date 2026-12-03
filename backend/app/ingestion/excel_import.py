"""
IdeaScope – Excel/CSV import for past projects.
Owner: Member 3 (Sarmad Arshad)

Reads Excel/CSV files, maps columns, performs batch insert with duplicate detection.
Creates an ImportBatch record and queues process_abstract jobs.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from sqlalchemy.orm import Session

from app.ingestion.dedupe import find_earlier_project, is_duplicate
from app.ingestion.normalize import normalize_project_type, normalize_sdg_text
from app.models.import_batch import ImportBatch
from app.models.past_project import PastProject
from app.models.past_project_sdg import past_project_sdgs
from app.worker.queue import enqueue_job

# ==============================================================================
# COLUMN MAPPING CONFIGURATION
# ==============================================================================
# Column mapping for Excel/CSV import.
# From design requirements: ID, Project Title, Project Category, Project Related
# to SDG, Project Abstract. No Year column; batch is supplied by admin form field.
DEFAULT_COLUMN_MAPPING = {
    "id": "ID",
    "title": "Project Title",
    "abstract": "Project Abstract",
    "project_type": "Project Category",  # Maps to project_type, not categories FK
    "sdgs": "Project Related to SDG",
}


def get_column_mapping(db: Session) -> dict[str, str]:
    """
    Get column mapping from settings or use default.
    Admin can configure this via settings table.
    """
    # TODO: Implement settings-based column mapping
    # For now, return default
    return DEFAULT_COLUMN_MAPPING


# ==============================================================================


class ImportResult:
    """Result of an import operation."""

    def __init__(self):
        self.total_rows = 0
        self.created = 0
        self.duplicates = 0  # same project repeated inside this batch: skipped
        self.earlier_matches = 0  # kept, but looks like a project of another batch
        self.failed = 0
        self.errors: list[str] = []


def import_excel_file(
    db: Session,
    file_path: str | Path,
    batch_id: int,
    actor_id: int,
) -> ImportResult:
    """
    Import past projects from Excel/CSV file.

    Args:
        db: SQLAlchemy session.
        file_path: Path to Excel/CSV file.
        batch_id: ImportBatch ID for tracking.
        actor_id: User performing the import.

    Returns:
        ImportResult with counts and errors.
    """
    result = ImportResult()
    path = Path(file_path)

    # Update batch status and extract batch label
    batch = db.get(ImportBatch, batch_id)
    if batch:
        batch.status = "processing"
        db.flush()
    batch_label = batch.batch if batch else ""

    try:
        # Read file
        if path.suffix.lower() == ".csv":
            df = pd.read_csv(path)
        else:
            df = pd.read_excel(path)

        # Clean headers: strip whitespace and remove non-breaking spaces
        df.columns = [str(c).replace("\xa0", " ").strip() for c in df.columns]

        result.total_rows = len(df)

        # Get column mapping
        col_map = get_column_mapping(db)

        # Update col_map to find the actual project_type column (may have long descriptive text)
        for col in df.columns:
            if col.startswith("Project Category"):
                col_map["project_type"] = col
                break

        # Validate required columns
        required = ["title", "abstract"]
        for key in required:
            if col_map[key] not in df.columns:
                raise ValueError(f"Missing required column: {col_map[key]}")

        # Process each row
        for idx, row in df.iterrows():
            try:
                _process_row(db, row, col_map, batch_id, batch_label, actor_id, result)
            except (ValueError, KeyError, AttributeError) as e:
                result.failed += 1
                result.errors.append(f"Row {idx + 2}: {e!s}")

        # Update batch status and counts (use new field names)
        if batch:
            if result.failed > 0:
                batch.status = "completed"  # Partial success
            else:
                batch.status = "completed"
            batch.total_rows = result.total_rows
            batch.created_count = result.created
            batch.duplicate_count = result.duplicates
            batch.failed_count = result.failed
            db.flush()

    except (OSError, ValueError, KeyError) as e:
        result.errors.append(f"Import failed: {e!s}")
        if batch:
            batch.status = "failed"
            db.flush()

    return result


def _process_row(
    db: Session,
    row: pd.Series,
    col_map: dict[str, str],
    batch_id: int,
    batch_label: str,
    actor_id: int,
    result: ImportResult,
) -> None:
    """Process a single row from the Excel/CSV file."""
    import hashlib

    # Extract values
    title = str(row[col_map["title"]]).strip()
    abstract = str(row[col_map["abstract"]]).strip()

    # Validate
    if not title or title == "nan":
        raise ValueError("Title is empty")
    if not abstract or abstract == "nan":
        raise ValueError("Abstract is empty")

    # Same project repeated in this batch (several members sent the form): skip it.
    # A similar project from another batch is kept (see find_earlier_project below).
    is_dup, _dup_id = is_duplicate(db, title, abstract, batch=batch_label)
    if is_dup:
        result.duplicates += 1
        return
    earlier = find_earlier_project(db, title, abstract, batch_label) if batch_label else None

    # Extract optional fields
    project_type = None
    if col_map.get("project_type") in row.index:
        type_text = str(row[col_map["project_type"]]).strip()
        if type_text and type_text != "nan":
            project_type = normalize_project_type(type_text)

    sdg_numbers = []
    sdg_raw = None
    if col_map.get("sdgs") in row.index:
        sdg_text = str(row[col_map["sdgs"]]).strip()
        if sdg_text and sdg_text != "nan":
            sdg_raw = sdg_text  # Save raw text
            sdg_numbers = normalize_sdg_text(sdg_text)

    # Compute content hash for deduplication tracking
    content_hash = hashlib.sha256(f"{title}|{abstract}".encode()).hexdigest()

    # Create past project
    proj = PastProject(
        import_batch_id=batch_id,
        title=title,
        abstract=abstract,
        project_type=project_type,
        content_hash=content_hash,
        batch=batch_label,
        abstract_words=len(abstract.split()),
        sdg_raw=sdg_raw,
    )
    if earlier is not None:
        earlier_id, earlier_batch, score = earlier
        proj.duplicate_of_id = earlier_id
        proj.needs_review = True
        proj.review_notes = (
            f"Looks like project #{earlier_id} of batch {earlier_batch} "
            f"(similarity {score}). Kept: the idea may have been built again. "
            "If the same file was uploaded twice, delete this one."
        )
        result.earlier_matches += 1
    db.add(proj)
    db.flush()

    # Add SDGs
    for num in sdg_numbers:
        db.execute(
            past_project_sdgs.insert().values(
                past_project_id=proj.id,
                sdg_number=num,
                source="file",
            )
        )

    # Queue processing job for new projects
    enqueue_job(db, "process_abstract", target_id=proj.id, created_by=actor_id)

    result.created += 1
