"""
IdeaScope – Proposal service.
Owner: Member 3 (Sarmad Arshad)

Business logic for student proposal flow, document upload, and final scope.
"""

from __future__ import annotations

import os
import secrets
from datetime import datetime
from pathlib import Path

from fastapi import HTTPException, UploadFile
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.audit import write_audit
from app.core.config import settings
from app.models.document import Document
from app.models.final_scope import FinalScope, FinalScopeSDG
from app.models.group import GroupMember
from app.models.proposal import Proposal
from app.schemas.proposals import (
    DocumentResponse,
    FinalScopeCreate,
    FinalScopeResponse,
    ProposalCreate,
    ProposalListItem,
    ProposalListResponse,
    ProposalResponse,
    ProposalUpdate,
)
from app.services.quota_service import increment_quota
from app.worker.queue import enqueue_job

# Allowed MIME types for uploaded documents
ALLOWED_MIME_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",  # .docx
    "text/plain",
}
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}


def create_proposal(
    db: Session, group_id: int, data: ProposalCreate, user_id: int
) -> ProposalResponse:
    """
    Student creates a new proposal for their group.
    Document is uploaded separately.
    """
    # Verify user is a member of the group
    stmt = select(GroupMember).where(
        (GroupMember.group_id == group_id) & (GroupMember.user_id == user_id)
    )
    membership = db.scalar(stmt)
    if membership is None:
        raise HTTPException(status_code=403, detail="not_group_member")

    # Create proposal
    proposal = Proposal(
        group_id=group_id,
        title=data.title,
        description=data.description,
        objectives=data.objectives,
        features=data.features,
        status="draft",
    )
    db.add(proposal)
    db.flush()

    write_audit(
        db,
        actor_id=user_id,
        action="proposal.created",
        target_type="Proposal",
        target_id=proposal.id,
        details={"group_id": group_id, "title": data.title},
    )

    return _build_proposal_response(db, proposal)


def upload_document(
    db: Session, proposal_id: int, file: UploadFile, user_id: int
) -> DocumentResponse:
    """
    Upload a document (PDF/DOCX/TXT) for a proposal.
    Saves file to disk and creates Document record.
    Text extraction happens in background (via analyze job).
    """
    proposal = db.get(Proposal, proposal_id)
    if proposal is None:
        raise HTTPException(status_code=404, detail="proposal_not_found")

    # Verify user is a member of the proposal's group
    stmt = select(GroupMember).where(
        (GroupMember.group_id == proposal.group_id) & (GroupMember.user_id == user_id)
    )
    membership = db.scalar(stmt)
    if membership is None:
        raise HTTPException(status_code=403, detail="not_group_member")

    # Validate file type
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="unsupported_file_type")

    # Validate MIME type
    if file.content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(status_code=400, detail="unsupported_mime_type")

    # Validate file size
    max_size_bytes = settings.max_upload_mb * 1024 * 1024
    file.file.seek(0, os.SEEK_END)
    file_size = file.file.tell()
    file.file.seek(0)
    if file_size > max_size_bytes:
        raise HTTPException(status_code=400, detail="file_too_large")

    # Sanitize filename
    safe_filename = _sanitize_filename(file.filename or "document")
    # Generate unique filename
    unique_name = f"{proposal_id}_{secrets.token_hex(8)}_{safe_filename}"
    file_path = Path(settings.upload_dir) / unique_name

    # Ensure upload directory exists
    file_path.parent.mkdir(parents=True, exist_ok=True)

    # Save file
    with file_path.open("wb") as f:
        f.write(file.file.read())

    # Create Document record
    doc = Document(
        proposal_id=proposal_id,
        filename=safe_filename,
        file_path=str(file_path.relative_to(settings.upload_dir)),
        file_size=file_size,
        mime_type=file.content_type or "application/octet-stream",
    )
    db.add(doc)
    db.flush()

    write_audit(
        db,
        actor_id=user_id,
        action="document.uploaded",
        target_type="Document",
        target_id=doc.id,
        details={"proposal_id": proposal_id, "filename": safe_filename},
    )

    return DocumentResponse.model_validate(doc)


def get_proposal(db: Session, proposal_id: int, user_id: int, is_admin: bool) -> ProposalResponse:
    """
    Retrieve one proposal.
    Students can only view their own group's proposals.
    Admins can view any.
    """
    proposal = db.get(Proposal, proposal_id)
    if proposal is None:
        raise HTTPException(status_code=404, detail="proposal_not_found")

    # Access control
    if not is_admin:
        stmt = select(GroupMember).where(
            (GroupMember.group_id == proposal.group_id) & (GroupMember.user_id == user_id)
        )
        membership = db.scalar(stmt)
        if membership is None:
            raise HTTPException(status_code=403, detail="forbidden")

    return _build_proposal_response(db, proposal)


def list_proposals(
    db: Session,
    user_id: int,
    is_admin: bool,
    page: int = 1,
    page_size: int = 20,
) -> ProposalListResponse:
    """
    List proposals.
    Students see only their group's proposals.
    Admins see all.
    """
    stmt = select(Proposal)

    if not is_admin:
        # Filter to user's group
        subq = select(GroupMember.group_id).where(GroupMember.user_id == user_id).scalar_subquery()
        stmt = stmt.where(Proposal.group_id.in_(subq))

    # Count total
    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = db.scalar(count_stmt) or 0

    # Paginate
    stmt = stmt.order_by(Proposal.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    rows = db.scalars(stmt).all()

    items = [ProposalListItem.model_validate(r) for r in rows]
    return ProposalListResponse(items=items, total=total, page=page, page_size=page_size)


def update_proposal(
    db: Session, proposal_id: int, data: ProposalUpdate, user_id: int, is_admin: bool
) -> ProposalResponse:
    """
    Update proposal metadata.
    """
    proposal = db.get(Proposal, proposal_id)
    if proposal is None:
        raise HTTPException(status_code=404, detail="proposal_not_found")

    # Access control
    if not is_admin:
        stmt = select(GroupMember).where(
            (GroupMember.group_id == proposal.group_id) & (GroupMember.user_id == user_id)
        )
        membership = db.scalar(stmt)
        if membership is None:
            raise HTTPException(status_code=403, detail="forbidden")

    # Update fields
    if data.title is not None:
        proposal.title = data.title
    if data.description is not None:
        proposal.description = data.description
    if data.objectives is not None:
        proposal.objectives = data.objectives
    if data.features is not None:
        proposal.features = data.features

    db.flush()

    write_audit(
        db,
        actor_id=user_id,
        action="proposal.updated",
        target_type="Proposal",
        target_id=proposal_id,
    )

    return _build_proposal_response(db, proposal)


def analyze_proposal(db: Session, proposal_id: int, user_id: int, is_admin: bool) -> None:
    """
    Student or admin triggers AI analysis.
    Queues 'analyze_proposal' job.
    """
    proposal = db.get(Proposal, proposal_id)
    if proposal is None:
        raise HTTPException(status_code=404, detail="proposal_not_found")

    # Access control
    if not is_admin:
        stmt = select(GroupMember).where(
            (GroupMember.group_id == proposal.group_id) & (GroupMember.user_id == user_id)
        )
        membership = db.scalar(stmt)
        if membership is None:
            raise HTTPException(status_code=403, detail="forbidden")

    # Update status
    proposal.status = "analyzing"
    db.flush()

    # Queue job
    enqueue_job(db, "analyze_proposal", target_id=proposal.id, created_by=user_id)

    write_audit(
        db,
        actor_id=user_id,
        action="proposal.analyze_queued",
        target_type="Proposal",
        target_id=proposal_id,
    )


def confirm_final_scope(
    db: Session, proposal_id: int, data: FinalScopeCreate, user_id: int
) -> FinalScopeResponse:
    """
    Student confirms final scope after reviewing readiness report.
    Increments quota usage for the category/year.
    """
    proposal = db.get(Proposal, proposal_id)
    if proposal is None:
        raise HTTPException(status_code=404, detail="proposal_not_found")

    # Access control
    stmt = select(GroupMember).where(
        (GroupMember.group_id == proposal.group_id) & (GroupMember.user_id == user_id)
    )
    membership = db.scalar(stmt)
    if membership is None:
        raise HTTPException(status_code=403, detail="forbidden")

    # Check if already finalized
    existing = db.scalar(select(FinalScope).where(FinalScope.proposal_id == proposal_id))
    if existing is not None:
        raise HTTPException(status_code=400, detail="already_finalized")

    # Increment quota (raises 400 if full)
    increment_quota(db, year=data.year, category_id=data.category_id)

    # Create final scope
    final_scope = FinalScope(
        proposal_id=proposal_id,
        final_title=data.final_title,
        final_objectives=data.final_objectives,
        final_features=data.final_features,
        category_id=data.category_id,
        year=data.year,
    )
    db.add(final_scope)
    db.flush()

    # Add SDGs
    for num in data.sdg_numbers:
        db.add(FinalScopeSDG(final_scope_id=final_scope.id, sdg_number=num))
    db.flush()

    # Update proposal status
    proposal.status = "finalized"
    db.flush()

    write_audit(
        db,
        actor_id=user_id,
        action="final_scope.confirmed",
        target_type="FinalScope",
        target_id=final_scope.id,
        details={
            "proposal_id": proposal_id,
            "category_id": data.category_id,
            "year": data.year,
        },
    )

    return _build_final_scope_response(db, final_scope)


def get_final_scope(db: Session, proposal_id: int, user_id: int, is_admin: bool) -> FinalScopeResponse:
    """
    Retrieve final scope for a proposal.
    """
    final_scope = db.scalar(select(FinalScope).where(FinalScope.proposal_id == proposal_id))
    if final_scope is None:
        raise HTTPException(status_code=404, detail="final_scope_not_found")

    # Access control
    proposal = db.get(Proposal, proposal_id)
    if proposal and not is_admin:
        stmt = select(GroupMember).where(
            (GroupMember.group_id == proposal.group_id) & (GroupMember.user_id == user_id)
        )
        membership = db.scalar(stmt)
        if membership is None:
            raise HTTPException(status_code=403, detail="forbidden")

    return _build_final_scope_response(db, final_scope)


def _build_proposal_response(db: Session, proposal: Proposal) -> ProposalResponse:
    """Helper: build proposal response with documents."""
    stmt = select(Document).where(Document.proposal_id == proposal.id)
    docs = db.scalars(stmt).all()
    doc_responses = [DocumentResponse.model_validate(d) for d in docs]

    return ProposalResponse(
        id=proposal.id,
        group_id=proposal.group_id,
        title=proposal.title,
        description=proposal.description,
        objectives=proposal.objectives,
        features=proposal.features,
        status=proposal.status,
        documents=doc_responses,
        created_at=proposal.created_at,
        updated_at=proposal.updated_at,
        analyzed_at=proposal.analyzed_at,
    )


def _build_final_scope_response(db: Session, final_scope: FinalScope) -> FinalScopeResponse:
    """Helper: build final scope response with SDGs."""
    stmt = select(FinalScopeSDG.sdg_number).where(FinalScopeSDG.final_scope_id == final_scope.id)
    sdg_numbers = list(db.scalars(stmt).all())

    return FinalScopeResponse(
        id=final_scope.id,
        proposal_id=final_scope.proposal_id,
        final_title=final_scope.final_title,
        final_objectives=final_scope.final_objectives,
        final_features=final_scope.final_features,
        category_id=final_scope.category_id,
        sdg_numbers=sdg_numbers,
        year=final_scope.year,
        confirmed_at=final_scope.confirmed_at,
    )


def _sanitize_filename(filename: str) -> str:
    """Remove unsafe characters from filename."""
    # Keep only alphanumeric, dots, hyphens, underscores
    safe = "".join(c for c in filename if c.isalnum() or c in "._-")
    # Limit length
    if len(safe) > 255:
        safe = safe[:255]
    return safe or "document"
