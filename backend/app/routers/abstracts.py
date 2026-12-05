"""
IdeaScope – Abstracts router (past FYP project management).
Owner: Member 3 (Sarmad Arshad)

Endpoints for managing past project abstracts and Excel imports.
"""

from __future__ import annotations

import re
import uuid
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.audit import write_audit
from app.core.config import settings
from app.core.deps import get_current_user, get_db, require_admin
from app.models.user import User
from app.schemas.abstracts import (
    BatchSummary,
    BatchVisibility,
    ImportBatchResponse,
    PastProjectCreate,
    PastProjectResponse,
    PastProjectUpdate,
)
from app.services.abstract_service import AbstractService
from app.worker.queue import enqueue_job

# Router with correct prefix (no /api)
router = APIRouter(prefix="/abstracts", tags=["abstracts"])


@router.post("/import", response_model=ImportBatchResponse, status_code=status.HTTP_202_ACCEPTED)
async def import_excel(
    file: Annotated[UploadFile, File(...)],
    batch: Annotated[str, Form(...)],
    db: Annotated[Session, Depends(get_db)],
    current_admin: Annotated[User, Depends(require_admin)],
):
    """
    Import past projects from Excel file (admin-only).

    Parameters:
    - file: Excel or CSV file with columns: ID, Project Title, Project Category,
            Project Related to SDG, Project Abstract
    - batch: Batch label (e.g., "2022F", "2023S") to associate with imported projects

    Returns import batch tracking info with 202 ACCEPTED status.
    """
    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="No file provided",
        )

    # Validate file extension
    file_ext = Path(file.filename).suffix.lower()
    if file_ext not in [".xlsx", ".xls", ".csv"]:
        raise HTTPException(
            status_code=400,
            detail="File must be Excel (.xlsx, .xls) or CSV (.csv)",
        )

    # the batch label becomes part of the file name: allow only a short plain label
    batch = (batch or "").strip()
    if not re.fullmatch(r"[0-9A-Za-z][0-9A-Za-z_-]{0,19}", batch):
        raise HTTPException(status_code=422, detail="invalid_batch_label")

    # Save file to shared volume (mounted at /data/uploads in both api and worker).
    # The stored name is ours (batch + random id), never the client's file name, so a
    # name like '../../x.xlsx' cannot write outside the folder.
    temp_dir = Path(settings.upload_dir) / "imports"
    temp_dir.mkdir(parents=True, exist_ok=True)
    temp_file = temp_dir / f"{batch}_{uuid.uuid4().hex}{file_ext}"

    try:
        # Read file async, write synchronously
        contents = await file.read()
        temp_file.write_bytes(contents)

        # Create ImportBatch record
        from app.models.import_batch import ImportBatch

        import_batch = ImportBatch(
            file_name=str(temp_file),  # Store full path
            batch=batch,
            uploaded_by=current_admin.id,
            status="queued",
        )
        db.add(import_batch)
        db.flush()

        # Enqueue import job
        enqueue_job(db, "import_file", target_id=import_batch.id, created_by=current_admin.id)
        write_audit(
            db,
            current_admin.id,
            "abstracts.imported",
            "ImportBatch",
            import_batch.id,
            {"batch": batch},
        )
        db.commit()

        return ImportBatchResponse(
            id=import_batch.id,
            file_name=import_batch.file_name,
            batch=import_batch.batch,
            status=import_batch.status,
            total_rows=import_batch.total_rows,
            created_count=import_batch.created_count,
            duplicate_count=import_batch.duplicate_count,
            failed_count=import_batch.failed_count,
            uploaded_by=import_batch.uploaded_by,
            created_at=import_batch.created_at,
        )

    except (OSError, ValueError) as e:
        # Clean up temp file on error
        if temp_file.exists():
            temp_file.unlink()
        raise HTTPException(status_code=500, detail="import_failed") from e


@router.get("/import/{batch_id}", response_model=ImportBatchResponse)
async def get_import_batch_status(
    batch_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
):
    """Get import batch status and statistics."""
    service = AbstractService(db)
    batch = service.get_import_batch(batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="Import batch not found")
    return batch


@router.post("", response_model=PastProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_abstract(
    abstract: PastProjectCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
):
    """Create a new past project abstract."""
    service = AbstractService(db)
    project = service.create_past_project(abstract, current_user.id)
    enqueue_job(db, "process_abstract", target_id=project.id, created_by=current_user.id)
    db.commit()
    return project


@router.get("", response_model=list[PastProjectResponse])
async def list_abstracts(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    skip: int = 0,
    limit: int = 100,
    batch: str | None = None,
    status_filter: str | None = None,
    needs_review: bool | None = None,
    q: str | None = None,
):
    """List past projects. needs_review=true: the admin's review list (for example
    projects that look like a project of an earlier batch). q: search title/abstract."""
    service = AbstractService(db)
    return service.list_past_projects(skip, min(limit, 500), batch, status_filter, needs_review, q)


# ── whole batches (admin) ──────────────────────────────────────────────────────


@router.get("/batches", response_model=list[BatchSummary])
def list_batches(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
):
    """Every batch with its counts (processed, processing, failed, review, hidden)."""
    return AbstractService(db).list_batches()


@router.post("/batches/{batch}/visibility")
def set_batch_visibility(
    batch: str,
    body: BatchVisibility,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
):
    """Hide a batch from the AI comparison (kept in the database), or show it again."""
    count = AbstractService(db).set_batch_hidden(batch, body.hidden)
    if count == 0:
        raise HTTPException(status_code=404, detail="batch_not_found")
    write_audit(
        db,
        current_user.id,
        "abstracts.batch_hidden" if body.hidden else "abstracts.batch_shown",
        "Batch",
        None,
        {"batch": batch, "projects": count},
    )
    db.commit()
    return {"batch": batch, "hidden": body.hidden, "projects": count}


@router.delete("/batches/{batch}")
def delete_batch(
    batch: str,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
    confirm: str = "",
):
    """Delete every project of a batch. The batch label must be repeated in ?confirm=."""
    if confirm != batch:
        raise HTTPException(status_code=422, detail="confirm_batch_label")
    count = AbstractService(db).delete_batch(batch)
    if count == 0:
        raise HTTPException(status_code=404, detail="batch_not_found")
    write_audit(
        db,
        current_user.id,
        "abstracts.batch_deleted",
        "Batch",
        None,
        {"batch": batch, "projects": count},
    )
    db.commit()
    return {"batch": batch, "deleted": count}


@router.get("/{abstract_id}", response_model=PastProjectResponse)
async def get_abstract(
    abstract_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    """Get a specific past project abstract by ID."""
    service = AbstractService(db)
    abstract = service.get_past_project(abstract_id)
    if not abstract:
        raise HTTPException(status_code=404, detail="Past project not found")
    return abstract


@router.patch("/{abstract_id}", response_model=PastProjectResponse)
async def update_abstract(
    abstract_id: int,
    update_data: PastProjectUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
):
    """Update a past project. A changed title or abstract runs the AI extraction again."""
    service = AbstractService(db)
    changed_text = bool({"title", "abstract"} & update_data.model_fields_set)
    updated = service.update_past_project(abstract_id, update_data)
    if not updated:
        raise HTTPException(status_code=404, detail="Past project not found")
    if changed_text and not service.process_job_running(abstract_id):
        updated.status = "pending"
        enqueue_job(db, "process_abstract", target_id=abstract_id, created_by=current_user.id)
        db.commit()
        db.refresh(updated)
    return updated


@router.delete("/{abstract_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_abstract(
    abstract_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
):
    """Delete a past project abstract."""
    service = AbstractService(db)
    deleted = service.delete_past_project(abstract_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Past project not found")
    write_audit(db, current_user.id, "abstracts.deleted", "PastProject", abstract_id)
    db.commit()


@router.post("/{abstract_id}/reprocess", response_model=PastProjectResponse)
async def reprocess_abstract(
    abstract_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
):
    """Run the AI extraction again for one past project (admin only)."""
    service = AbstractService(db)
    if service.get_past_project(abstract_id) is None:
        raise HTTPException(status_code=404, detail="Past project not found")
    if service.process_job_running(abstract_id):
        raise HTTPException(status_code=409, detail="processing_running")
    reprocessed = service.reprocess_past_project(abstract_id)
    enqueue_job(db, "process_abstract", target_id=abstract_id, created_by=current_user.id)
    db.commit()
    db.refresh(reprocessed)
    return reprocessed
