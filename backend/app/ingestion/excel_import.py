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

from app.ingestion.dedupe import is_duplicate
from app.ingestion.normalize import normalize_sdg_text
from app.models.import_batch import ImportBatch
from app.models.past_project import PastProject, PastProjectSDG
from app.services.settings_service import get_setting_value
from app.worker.queue import enqueue_job

# ══════════════════════════════════════════════════════════════════════════════
# ⚠️  COLUMN MAPPING CONFIGURATION
# ══════════════════════════════════════════════════════════════════════════════
# This mapping must be updated with actual Excel column names.
# Ask admin for a sample file/headers before finalizing.
#
# Expected columns in Excel/CSV:
# - Title (required)
# - Abstract/Description (required)
# - Year (required)
# - Category (optional)
# - SDGs (optional, comma-separated or text)
#
# TODO: Update these with real column names from sample Excel file.
DEFAULT_COLUMN_MAPPING = {
    "title": "Title",  # Excel column name for project title
    "abstract": "Abstract",  # Excel column name for abstract/description
    "year": "Year",  # Excel column name for year
    "category": "Category",  # Optional: category name
    "sdgs": "SDGs",  # Optional: SDG text or numbers
}


def get_column_mapping(db: Session) -> dict[str, str]:
    """
    Get column mapping from settings or use default.
    Admin can configure this via settings table.
    """
    # TODO: Implement settings-based column mapping
    # For now, return default
    return DEFAULT_COLUMN_MAPPING


# ══════════════════════════════════════════════════════════════════════════════


class ImportResult:
    """Result of an import operation."""

    def __init__(self):
        self.total_rows = 0
        self.inserted = 0
        self.duplicates = 0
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

    # Update batch status
    batch = db.get(ImportBatch, batch_id)
    if batch:
        batch.status = "processing"
        db.flush()

    try:
        # Read file
        if path.suffix.lower() == ".csv":
            df = pd.read_csv(path)
        else:
            df = pd.read_excel(path)

        result.total_rows = len(df)

        # Get column mapping
        col_map = get_column_mapping(db)

        # Validate required columns
        required = ["title", "abstract", "year"]
        for key in required:
            if col_map[key] not in df.columns:
                raise ValueError(f"Missing required column: {col_map[key]}")

        # Process each row
        for idx, row in df.iterrows():
            try:
                _process_row(db, row, col_map, batch_id, actor_id, result)
            except Exception as e:
                result.failed += 1
                result.errors.append(f"Row {idx + 2}: {e!s}")

        # Update batch
        if batch:
            batch.status = "done"
            batch.total_rows = result.total_rows
            batch.inserted = result.inserted
            batch.duplicates = result.duplicates
            batch.failed = result.failed
            if result.errors:
                batch.error = "; ".join(result.errors[:5])  # First 5 errors
            db.flush()

    except Exception as e:
        result.errors.append(f"Import failed: {e!s}")
        if batch:
            batch.status = "failed"
            batch.error = str(e)
            db.flush()

    return result


def _process_row(
    db: Session,
    row: pd.Series,
    col_map: dict[str, str],
    batch_id: int,
    actor_id: int,
    result: ImportResult,
) -> None:
    """Process a single row from the Excel/CSV file."""
    # Extract values
    title = str(row[col_map["title"]]).strip()
    abstract = str(row[col_map["abstract"]]).strip()
    year_val = row[col_map["year"]]

    # Validate
    if not title or title == "nan":
        raise ValueError("Title is empty")
    if not abstract or abstract == "nan":
        raise ValueError("Abstract is empty")

    # Parse year
    try:
        year = int(year_val)
        if year < 2000 or year > 2100:
            raise ValueError(f"Invalid year: {year}")
    except (ValueError, TypeError):
        raise ValueError(f"Invalid year value: {year_val}")

    # Check for duplicates
    is_dup, dup_id = is_duplicate(db, title, abstract)
    if is_dup:
        result.duplicates += 1
        return

    # Extract optional fields
    category_id = None
    if "category" in col_map and col_map["category"] in row.index:
        category_name = str(row[col_map["category"]]).strip()
        if category_name and category_name != "nan":
            # TODO: Map category name to category_id
            # For now, leave as None
            pass

    sdg_numbers = []
    if "sdgs" in col_map and col_map["sdgs"] in row.index:
        sdg_text = str(row[col_map["sdgs"]]).strip()
        if sdg_text and sdg_text != "nan":
            sdg_numbers = normalize_sdg_text(sdg_text)

    # Create past project
    proj = PastProject(
        import_batch_id=batch_id,
        raw_title=title,
        raw_abstract=abstract,
        year=year,
        category_id=category_id,
    )
    db.add(proj)
    db.flush()

    # Add SDGs
    for num in sdg_numbers:
        db.add(PastProjectSDG(past_project_id=proj.id, sdg_number=num))

    # Queue processing job
    enqueue_job(db, "process_abstract", target_id=proj.id, created_by=actor_id)

    result.inserted += 1
