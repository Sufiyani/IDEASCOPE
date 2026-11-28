"""
IdeaScope – Proposals router.
Owner: Member 3 (Sarmad Arshad)

Student endpoints for proposal submission, document upload, and final scope.
"""

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from app.core.constants import ROLE_ADMIN
from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.schemas.proposals import (
    DocumentResponse,
    FinalScopeCreate,
    FinalScopeResponse,
    ProposalCreate,
    ProposalListResponse,
    ProposalResponse,
    ProposalUpdate,
)
from app.services.proposal_service import (
    analyze_proposal,
    confirm_final_scope,
    create_proposal,
    get_final_scope,
    get_proposal,
    list_proposals,
    update_proposal,
    upload_document,
)

router = APIRouter(tags=["Proposals"])


@router.post("/proposals", response_model=ProposalResponse, summary="Create proposal")
def create_proposal_endpoint(
    data: ProposalCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """
    Student: create a new proposal for their group.
    Document upload is a separate step.
    """
    # Get user's group
    from app.models.group import GroupMember
    from sqlalchemy import select

    stmt = select(GroupMember.group_id).where(GroupMember.user_id == user.id)
    group_id = db.scalar(stmt)

    if group_id is None:
        raise HTTPException(status_code=400, detail="not_in_group")

    proposal = create_proposal(db, group_id, data, user.id)
    db.commit()
    return proposal


@router.get("/proposals", response_model=ProposalListResponse, summary="List proposals")
def list_proposals_endpoint(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """
    List proposals.
    Students see only their group's proposals.
    Admins see all.
    """
    is_admin = user.role == ROLE_ADMIN
    return list_proposals(db, user.id, is_admin, page, page_size)


@router.get("/proposals/{id}", response_model=ProposalResponse, summary="Get proposal")
def get_proposal_endpoint(
    id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """
    Retrieve one proposal.
    Students can only view their group's proposals.
    Admins can view any.
    """
    is_admin = user.role == ROLE_ADMIN
    return get_proposal(db, id, user.id, is_admin)


@router.patch("/proposals/{id}", response_model=ProposalResponse, summary="Update proposal")
def update_proposal_endpoint(
    id: int,
    data: ProposalUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """
    Update proposal metadata.
    Students can update their group's proposals.
    Admins can update any.
    """
    is_admin = user.role == ROLE_ADMIN
    proposal = update_proposal(db, id, data, user.id, is_admin)
    db.commit()
    return proposal


@router.post(
    "/proposals/{id}/documents",
    response_model=DocumentResponse,
    summary="Upload proposal document",
)
async def upload_document_endpoint(
    id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """
    Upload a document (PDF/DOCX/TXT) for a proposal.
    """
    doc = upload_document(db, id, file, user.id)
    db.commit()
    return doc


@router.post("/proposals/{id}/analyze", status_code=202, summary="Analyze proposal")
def analyze_proposal_endpoint(
    id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """
    Student or admin triggers AI analysis.
    Queues 'analyze_proposal' job.
    Client should poll GET /jobs/{id} for progress.
    """
    is_admin = user.role == ROLE_ADMIN
    analyze_proposal(db, id, user.id, is_admin)
    db.commit()
    return {"message": "Analysis queued"}


@router.post(
    "/proposals/{id}/final-scope",
    response_model=FinalScopeResponse,
    summary="Confirm final scope",
)
def confirm_final_scope_endpoint(
    id: int,
    data: FinalScopeCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """
    Student confirms final scope after reviewing readiness report.
    Increments quota usage for the category/year.
    Raises 400 if quota is full.
    """
    final_scope = confirm_final_scope(db, id, data, user.id)
    db.commit()
    return final_scope


@router.get(
    "/proposals/{id}/final-scope",
    response_model=FinalScopeResponse,
    summary="Get final scope",
)
def get_final_scope_endpoint(
    id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """
    Retrieve final scope for a proposal.
    """
    is_admin = user.role == ROLE_ADMIN
    return get_final_scope(db, id, user.id, is_admin)
