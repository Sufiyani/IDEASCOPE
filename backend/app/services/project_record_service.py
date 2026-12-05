"""
IdeaScope – Project Record (Member 1, planned for Member 2).

Made when a proposal is accepted (with or without modifications): the approved scope
(title, features, objectives, category, SDGs) and the committee's conditions, one per
group. Phase 2 starts from it ("proposal_approved"). A correction away from acceptance
removes it again.
"""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import write_audit
from app.models.category import Category
from app.models.final_scope import FinalScope
from app.models.project_record import ProjectRecord
from app.models.proposal import Proposal

ACCEPTED = ("accepted", "accepted_with_modifications")


def _scope(db: Session, proposal: Proposal) -> dict:
    scope = db.scalar(select(FinalScope).where(FinalScope.proposal_id == proposal.id))
    if scope is None:
        return {"title": proposal.title}
    objectives = scope.objectives or {}
    if isinstance(objectives, dict):
        objectives = objectives.get("objectives", [])
    primary = db.get(Category, scope.primary_category_id)
    secondary = (
        db.get(Category, scope.secondary_category_id) if scope.secondary_category_id else None
    )
    return {
        "title": proposal.title,
        "year": proposal.year,
        "proposal_version": proposal.submitted_version,
        "scope_version": scope.version,
        "features": (scope.features or {}).get("features", []),
        "objectives": list(objectives),
        "primary_category": primary.name if primary else None,
        "secondary_category": secondary.name if secondary else None,
        "sdgs": sorted(s.number for s in scope.sdgs),
    }


def sync_for_decision(db: Session, proposal: Proposal, decision, actor_id: int) -> None:
    """Create/refresh the group's record on acceptance; remove it otherwise (no commit)."""
    record = db.scalar(select(ProjectRecord).where(ProjectRecord.group_id == proposal.group_id))
    if decision.decision in ACCEPTED:
        if record is None:
            record = ProjectRecord(
                group_id=proposal.group_id, proposal_id=proposal.id, approved_scope={}
            )
            db.add(record)
        record.proposal_id = proposal.id
        record.decision_id = decision.id
        record.stage = "proposal_approved"
        record.approved_scope = _scope(db, proposal)
        record.conditions = list(decision.conditions or [])
        record.updated_at = datetime.now(UTC)
        db.flush()
        write_audit(
            db,
            actor_id,
            "project_record.saved",
            "ProjectRecord",
            record.id,
            {"proposal_id": proposal.id, "event": "proposal_approved"},
        )
    elif record is not None and record.proposal_id == proposal.id:
        write_audit(
            db,
            actor_id,
            "project_record.removed",
            "ProjectRecord",
            record.id,
            {"proposal_id": proposal.id, "decision": decision.decision},
        )
        db.delete(record)


def get_for_proposal(db: Session, proposal_id: int, user) -> ProjectRecord:
    from app.services.proposal_service import ProposalService

    proposal = ProposalService(db).get_for(proposal_id, user)
    record = db.scalar(
        select(ProjectRecord).where(
            ProjectRecord.group_id == proposal.group_id, ProjectRecord.proposal_id == proposal.id
        )
    )
    if record is None:
        raise HTTPException(status_code=404, detail="no_project_record")
    return record
