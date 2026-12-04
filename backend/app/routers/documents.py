"""
IdeaScope – Document download (idea files and generated proposals).
Owner: Member 1 (built for the Generate Proposal page and the admin review).
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import get_current_user, get_db
from app.models.user import User
from app.services.proposal_service import ProposalService

router = APIRouter(prefix="/documents", tags=["documents"])

MEDIA_TYPES = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "txt": "text/plain; charset=utf-8",
}


@router.get("/{document_id}/download")
def download_document(
    document_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    """Download one file. Group members of its proposal and admins only."""
    path, document = ProposalService(db).document_file(
        document_id, current_user, Path(settings.upload_dir)
    )
    return FileResponse(
        path,
        media_type=MEDIA_TYPES.get(document.format, "application/octet-stream"),
        filename=document.file_name,
    )
