"""
IdeaScope – Past projects (abstracts) router.
Owner: Member 3 (Sarmad Arshad)

Admin endpoints for past project management and bulk import.
"""

from __future__ import annotations

import secrets
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import require_admin
# TEMPORARY: Excel import disabled due to pandas dependency
# from app.ingestion.excel_import import import_excel_file
from app.models.import_batch import ImportBatch
from app.models.user import User
from app.schemas.abstracts import (
    ImportBatchResponse,
    PastProjectCreate,
    PastProjectListResponse,
    PastProjectResponse,
    PastProjectUpdate,
)
from app.services.abstract_service import (
    create_past_project,
    delete_past_project,
    get_past_project,
    list_past_projects,
    reprocess_past_project,
    update_past_project,
)
from app.worker.queue import enqueue_job

router = APIRouter(prefix="/api/abstracts", tags=["Past Projects"])


@router.post("/abstracts", response_model=PastProjectResponse, summary="Create past project")
def create_abstract(
    data: PastProjectCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    """
    Admin: manually add one past project.
    Queues a 'process_abstract' job for AI extraction.
    """
    proj = create_past_project(db, data, import_batch_id=None, actor_id=user.id)
    db.commit()
    return proj


@router.get("/abstracts", response_model=PastProjectListResponse, summary="List past projects")
def list_abstracts(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    year: int | None = Query(None, ge=2000, le=2100),
    category_id: int | None = Query(None, ge=1, le=12),
    search: str | None = Query(None, max_length=200),
    db: Session = Depends(get_db),
    _user: User = Depends(require_admin),
):
    """
    Admin: paginated list of past projects with filters.
    """
    return list_past_projects(db, page, page_size, year, category_id, search)


@router.get("/abstracts/{id}", response_model=PastProjectResponse, summary="Get past project")
def get_abstract(
    id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_admin),
):
    """
    Admin: retrieve one past project by ID.
    """
    return get_past_project(db, id)


@router.patch("/abstracts/{id}", response_model=PastProjectResponse, summary="Update past project")
def update_abstract(
    id: int,
    data: PastProjectUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    """
    Admin: update past project metadata (not AI fields).
    """
    proj = update_past_project(db, id, data, user.id)
    db.commit()
    return proj


@router.delete("/abstracts/{id}", status_code=204, summary="Delete past project")
def delete_abstract(
    id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    """
    Admin: delete a past project.
    """
    delete_past_project(db, id, user.id)
    db.commit()


@router.post(
    "/abstracts/{id}/reprocess",
    status_code=202,
    summary="Reprocess past project (queue AI job)",
)
def reprocess_abstract(
    id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    """
    Admin: trigger AI reprocessing by enqueueing a new job.
    """
    reprocess_past_project(db, id, user.id)
    db.commit()
    return {"message": "Reprocessing queued"}


@router.post("/abstracts/import", response_model=ImportBatchResponse, summary="Import Excel/CSV")
async def import_abstracts(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    """
    Admin: bulk import past projects from Excel/CSV file.
    Creates an import_batches record and queues processing jobs.
    Client should poll GET /jobs/{id} or GET /abstracts/import/{batch_id} for progress.
    """
    # Validate file type
    if not file.filename:
        raise HTTPException(status_code=400, detail="filename_missing")

    ext = Path(file.filename).suffix.lower()
    if ext not in [".xlsx", ".xls", ".csv"]:
        raise HTTPException(status_code=400, detail="unsupported_file_type")

    # Save uploaded file
    upload_dir = Path(settings.upload_dir) / "imports"
    upload_dir.mkdir(parents=True, exist_ok=True)
    unique_name = f"import_{secrets.token_hex(8)}_{file.filename}"
    file_path = upload_dir / unique_name

    with file_path.open("wb") as f:
        content = await file.read()
        f.write(content)

    # Create import batch record
    batch = ImportBatch(
        filename=file.filename,
        status="queued",
        imported_by=user.id,
    )
    db.add(batch)
    db.flush()

    # Queue import job (or run directly if fast enough)
    # TEMPORARY: Disabled until pandas is installed
    # For now, run directly
    try:
        # result = import_excel_file(db, file_path, batch.id, user.id)
        raise HTTPException(status_code=501, detail="Excel import temporarily disabled. Install pandas to enable.")
        batch.finished_at = datetime.now()
        db.commit()
    except HTTPException:
        raise
    except Exception as e:
        batch.status = "failed"
        batch.error = str(e)
        db.commit()
        raise HTTPException(status_code=500, detail="import_failed")

    return ImportBatchResponse.model_validate(batch)


@router.get(
    "/abstracts/import/{batch_id}",
    response_model=ImportBatchResponse,
    summary="Get import batch status",
)
def get_import_batch(
    batch_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_admin),
):
    """
    Admin: retrieve import batch status and counts.
    """
    batch = db.get(ImportBatch, batch_id)
    if batch is None:
        raise HTTPException(status_code=404, detail="batch_not_found")
    return ImportBatchResponse.model_validate(batch)
