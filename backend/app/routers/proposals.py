"""
IdeaScope – Proposals router (student FYP proposals).
Owner: Member 3 (Sarmad Arshad); authorization, idea upload and Final Scope by Member 1.

Students see and change only their own group's proposal; admins read all of them.
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.proposals import (
    DocumentResponse,
    FinalScopeCreate,
    FinalScopeResponse,
    IdeaUploadResponse,
    ProposalCreate,
    ProposalResponse,
    ProposalUpdate,
)
from app.services.proposal_service import ProposalService

router = APIRouter(prefix="/proposals", tags=["proposals"])

DB = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]


@router.post("", response_model=ProposalResponse, status_code=status.HTTP_201_CREATED)
def create_proposal(proposal: ProposalCreate, db: DB, current_user: CurrentUser):
    """Create the group's proposal (students only; one open proposal per group)."""
    return ProposalService(db).create_proposal(proposal, current_user)


@router.get("", response_model=list[ProposalResponse])
def list_proposals(
    db: DB,
    current_user: CurrentUser,
    skip: int = 0,
    limit: int = 100,
    group_id: int | None = None,
    year: int | None = None,
    status_filter: str | None = None,
):
    """Admins: all proposals. Students: only their own group's proposals."""
    return ProposalService(db).list_proposals(
        current_user, skip, limit, group_id, year, status_filter
    )


@router.get("/{proposal_id}", response_model=ProposalResponse)
def get_proposal(proposal_id: int, db: DB, current_user: CurrentUser):
    return ProposalService(db).get_for(proposal_id, current_user)


@router.patch("/{proposal_id}", response_model=ProposalResponse)
def update_proposal(
    proposal_id: int, update_data: ProposalUpdate, db: DB, current_user: CurrentUser
):
    """Edit the idea (group members, while draft / analyzed / major revision)."""
    return ProposalService(db).update_proposal(proposal_id, update_data, current_user)


@router.post(
    "/{proposal_id}/documents",
    response_model=IdeaUploadResponse,
    status_code=status.HTTP_201_CREATED,
)
def upload_idea_file(
    proposal_id: int,
    file: Annotated[UploadFile, File(...)],
    db: DB,
    current_user: CurrentUser,
):
    """Upload the idea document (PDF / DOCX / TXT).

    Its sections go into the matching form fields by their headings (problem, features,
    tools...); without known headings the whole text becomes the idea text."""
    limit = settings.max_upload_mb * 1024 * 1024
    content = file.file.read(limit + 1)  # sync endpoint: runs in the thread pool
    document, words, proposal_status, filled = ProposalService(db).upload_idea_file(
        proposal_id,
        file.filename or "",
        content,
        current_user,
        Path(settings.upload_dir),
        settings.max_upload_mb,
    )
    return {
        "document": document,
        "extracted_words": words,
        "proposal_status": proposal_status,
        "filled_fields": filled,
    }


@router.get("/{proposal_id}/documents", response_model=list[DocumentResponse])
def list_documents(proposal_id: int, db: DB, current_user: CurrentUser):
    """Files of a proposal: idea files and every generated proposal version (DOCX, PDF).
    Group members and admins; newest first."""
    return ProposalService(db).list_documents(proposal_id, current_user)


@router.post("/{proposal_id}/analyze", response_model=ProposalResponse)
def analyze_proposal(proposal_id: int, db: DB, current_user: CurrentUser):
    """Queue the AI analysis (group members only)."""
    return ProposalService(db).trigger_analysis(proposal_id, current_user)


@router.post(
    "/{proposal_id}/final-scope",
    response_model=FinalScopeResponse,
    status_code=status.HTTP_201_CREATED,
)
def confirm_final_scope(
    proposal_id: int, scope_data: FinalScopeCreate, db: DB, current_user: CurrentUser
):
    """Confirm (or change) the Final Scope after the Readiness Report."""
    return ProposalService(db).confirm_final_scope(proposal_id, scope_data, current_user)


@router.get("/{proposal_id}/final-scope", response_model=FinalScopeResponse)
def get_final_scope(proposal_id: int, db: DB, current_user: CurrentUser):
    return ProposalService(db).get_final_scope(proposal_id, current_user)
