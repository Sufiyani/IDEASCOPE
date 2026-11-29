"""
IdeaScope – Proposals service.
Owner: Member 3 (Sarmad Arshad)
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.document import Document
from app.models.final_scope import FinalScope
from app.models.proposal import Proposal
from app.schemas.proposals import (
    FinalScopeCreate,
    ProposalCreate,
    ProposalUpdate,
)


class ProposalService:
    """Service for managing proposals."""

    def __init__(self, db: Session):
        self.db = db

    def create_proposal(self, data: ProposalCreate, created_by: int) -> Proposal:
        """Create a new proposal."""
        proposal = Proposal(
            group_id=data.group_id,
            year=data.year,
            title=data.title,
            project_type=data.project_type,
            form_data=data.form_data,
            idea_text=data.idea_text,
            status="draft",
            created_by=created_by,
        )
        self.db.add(proposal)
        self.db.commit()
        self.db.refresh(proposal)
        return proposal

    def list_proposals(
        self, skip: int = 0, limit: int = 100, group_id: int | None = None
    ) -> list[Proposal]:
        """List proposals with filters."""
        query = self.db.query(Proposal)
        if group_id:
            query = query.filter(Proposal.group_id == group_id)
        return query.offset(skip).limit(limit).all()

    def get_proposal(self, proposal_id: int) -> Proposal | None:
        """Get a proposal by ID."""
        return self.db.query(Proposal).filter(Proposal.id == proposal_id).first()

    def update_proposal(self, proposal_id: int, data: ProposalUpdate) -> Proposal | None:
        """Update a proposal."""
        proposal = self.get_proposal(proposal_id)
        if not proposal:
            return None

        update_data = data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(proposal, key, value)

        self.db.commit()
        self.db.refresh(proposal)
        return proposal

    def upload_document(
        self,
        proposal_id: int,
        file_name: str,
        file_path: str,
        file_size: int,
        mime_type: str,
        doc_type: str,
        uploaded_by: int,
    ) -> Document | None:
        """Upload a document for a proposal."""
        proposal = self.get_proposal(proposal_id)
        if not proposal:
            return None

        document = Document(
            proposal_id=proposal_id,
            file_name=file_name,
            file_path=file_path,
            file_size=file_size,
            mime_type=mime_type,
            doc_type=doc_type,
            uploaded_by=uploaded_by,
        )
        self.db.add(document)
        self.db.commit()
        self.db.refresh(document)
        return document

    def trigger_analysis(self, proposal_id: int, user_id: int | None = None) -> Proposal | None:
        """Trigger AI analysis for a proposal."""
        from app.worker.queue import enqueue_job

        proposal = self.get_proposal(proposal_id)
        if not proposal:
            return None

        # Update status to analyzing
        proposal.status = "analyzing"
        self.db.commit()

        # Enqueue analysis job
        enqueue_job(self.db, "analyze_proposal", target_id=proposal.id, created_by=user_id)
        self.db.commit()

        self.db.refresh(proposal)
        return proposal

    def create_final_scope(self, proposal_id: int, data: FinalScopeCreate) -> FinalScope | None:
        """Create final scope for a proposal."""
        proposal = self.get_proposal(proposal_id)
        if not proposal:
            return None

        # Check if final scope already exists
        existing = self.db.query(FinalScope).filter(FinalScope.proposal_id == proposal_id).first()
        if existing:
            return None

        final_scope = FinalScope(
            proposal_id=proposal_id,
            primary_category_id=data.primary_category_id,
            secondary_category_id=data.secondary_category_id,
            features=data.features,
        )
        self.db.add(final_scope)

        # Update proposal status
        proposal.status = "scope_confirmed"

        self.db.commit()
        self.db.refresh(final_scope)
        return final_scope

    def get_final_scope(self, proposal_id: int) -> FinalScope | None:
        """Get final scope for a proposal."""
        return self.db.query(FinalScope).filter(FinalScope.proposal_id == proposal_id).first()
