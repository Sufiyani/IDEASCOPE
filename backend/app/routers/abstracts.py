"""
IdeaScope – Abstracts router (past FYP project management).
Owner: Member 3 (Sarmad Arshad)

Endpoints for managing past project abstracts and Excel imports.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.abstracts import (
    PastProjectCreate,
    PastProjectResponse,
    PastProjectUpdate,
    ImportBatchResponse,
)
from app.services.abstract_service import AbstractService

# Router with correct prefix (no double /api/abstracts/abstracts)
router = APIRouter(prefix="/abstracts", tags=["abstracts"])


@router.post("/", response_model=PastProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_abstract(
    abstract: PastProjectCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    """Create a new past project abstract."""
    service = AbstractService(db)
    return service.create_past_project(abstract, current_user.id)


@router.get("/", response_model=list[PastProjectResponse])
async def list_abstracts(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    skip: int = 0,
    limit: int = 100,
    batch: str | None = None,
    status_filter: str | None = None,
):
    """List all past project abstracts with filters."""
    service = AbstractService(db)
    return service.list_past_projects(skip, limit, batch, status_filter)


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
    current_user: Annotated[User, Depends(get_current_user)],
):
    """Update a past project abstract."""
    service = AbstractService(db)
    updated = service.update_past_project(abstract_id, update_data)
    if not updated:
        raise HTTPException(status_code=404, detail="Past project not found")
    return updated


@router.delete("/{abstract_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_abstract(
    abstract_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    """Delete a past project abstract."""
    service = AbstractService(db)
    deleted = service.delete_past_project(abstract_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Past project not found")
    return None


@router.post("/{abstract_id}/reprocess", response_model=PastProjectResponse)
async def reprocess_abstract(
    abstract_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    """Reprocess a past project abstract (re-extract, re-analyze)."""
    service = AbstractService(db)
    reprocessed = service.reprocess_past_project(abstract_id)
    if not reprocessed:
        raise HTTPException(status_code=404, detail="Past project not found")
    return reprocessed


@router.post("/import", response_model=ImportBatchResponse, status_code=status.HTTP_202_ACCEPTED)
async def import_excel(
    file: Annotated[UploadFile, File(...)],
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    """
    Import past projects from Excel file.
    Returns import batch tracking info.
    """
    # Excel import temporarily disabled (pandas dependency issue)
    raise HTTPException(
        status_code=501,
        detail="Excel import temporarily disabled. Install pandas to enable this feature.",
    )


@router.get("/import/{batch_id}", response_model=ImportBatchResponse)
async def get_import_batch_status(
    batch_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    """Get import batch status and statistics."""
    service = AbstractService(db)
    batch = service.get_import_batch(batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="Import batch not found")
    return batch
