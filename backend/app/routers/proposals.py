"""
IdeaScope – Proposals router (student FYP proposals).
Owner: Member 3 (Sarmad Arshad)
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.proposals import (
    DocumentResponse,
    FinalScopeCreate,
    FinalScopeResponse,
    ProposalCreate,
    ProposalResponse,
    ProposalUpdate,
)
from app.services.proposal_service import ProposalService

router = APIRouter(prefix="/proposals", tags=["proposals"])


@router.post("/", response_model=ProposalResponse, status_code=status.HTTP_201_CREATED)
async def create_proposal(
    proposal: ProposalCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    """Create a new proposal."""
    service = ProposalService(db)
    return service.create_proposal(proposal, current_user.id)


@router.get("/", response_model=list[ProposalResponse])
async def list_proposals(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    skip: int = 0,
    limit: int = 100,
    group_id: int | None = None,
):
    """List all proposals with filters."""
    service = ProposalService(db)
    return service.list_proposals(skip, limit, group_id)


@router.get("/{proposal_id}", response_model=ProposalResponse)
async def get_proposal(
    proposal_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    """Get a specific proposal by ID."""
    service = ProposalService(db)
    proposal = service.get_proposal(proposal_id)
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found")
    return proposal


@router.patch("/{proposal_id}", response_model=ProposalResponse)
async def update_proposal(
    proposal_id: int,
    update_data: ProposalUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    """Update a proposal."""
    service = ProposalService(db)
    updated = service.update_proposal(proposal_id, update_data)
    if not updated:
        raise HTTPException(status_code=404, detail="Proposal not found")
    return updated


@router.post(
    "/{proposal_id}/documents",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    proposal_id: int,
    file: Annotated[UploadFile, File(...)],
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    doc_type: str = "supplementary",
):
    """Upload a document for a proposal."""
    # TODO: Implement actual file storage (S3/disk)
    # For now, return 501 Not Implemented
    raise HTTPException(
        status_code=501,
        detail="File upload not yet implemented. Storage backend needed.",
    )


@router.post("/{proposal_id}/analyze", response_model=ProposalResponse)
async def analyze_proposal(
    proposal_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    """Trigger AI analysis for a proposal."""
    service = ProposalService(db)
    analyzed = service.trigger_analysis(proposal_id)
    if not analyzed:
        raise HTTPException(status_code=404, detail="Proposal not found")
    return analyzed


@router.post(
    "/{proposal_id}/final-scope",
    response_model=FinalScopeResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_final_scope(
    proposal_id: int,
    scope_data: FinalScopeCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    """Create final scope for a proposal after student confirmation."""
    service = ProposalService(db)
    final_scope = service.create_final_scope(proposal_id, scope_data)
    if not final_scope:
        raise HTTPException(
            status_code=400, detail="Proposal not found or final scope already exists"
        )
    return final_scope


@router.get("/{proposal_id}/final-scope", response_model=FinalScopeResponse)
async def get_final_scope(
    proposal_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    """Get final scope for a proposal."""
    service = ProposalService(db)
    final_scope = service.get_final_scope(proposal_id)
    if not final_scope:
        raise HTTPException(status_code=404, detail="Final scope not found")
    return final_scope
