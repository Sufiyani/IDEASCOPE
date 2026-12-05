"""
IdeaScope – submit a proposal, record the committee decision, the review queue.
Owner: Member 1 (planned for Members 2 and 3 in work distribution v1.1).

Status flow:  generated --submit--> submitted --decision--> accepted |
              accepted_with_modifications | major_revision | disapproved
Major revision: the group changes the Final Scope, generates again and submits again
(a new round; the earlier decision stays in the history). Quota counts come from the
proposal status, so they follow every decision and correction by themselves.
"""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.audit import write_audit
from app.core.constants import ROLE_ADMIN
from app.models.decision import DECISIONS, Decision
from app.models.document import Document
from app.models.proposal import Proposal
from app.schemas.decisions import DecisionCorrect, DecisionCreate
from app.services.notification_service import notify_admins, notify_group
from app.services.project_record_service import sync_for_decision
from app.services.proposal_service import ProposalService

QUEUE_STATUSES = ("submitted", *DECISIONS)


def _admin_only(user) -> None:
    if user.role != ROLE_ADMIN:
        raise HTTPException(status_code=403, detail="forbidden")


def _proposal(db: Session, proposal_id: int) -> Proposal:
    proposal = db.get(Proposal, proposal_id)
    if proposal is None:
        raise HTTPException(status_code=404, detail="proposal_not_found")
    return proposal


def current_decision(db: Session, proposal_id: int) -> Decision | None:
    return db.scalar(
        select(Decision).where(Decision.proposal_id == proposal_id, Decision.is_current.is_(True))
    )


# ── student ──────────────────────────────────────────────────────────────────


def submit(db: Session, proposal_id: int, user) -> Proposal:
    """Submit the newest generated version to the committee (group members only)."""
    proposal = ProposalService(db).get_for_member(proposal_id, user)
    if proposal.status == "submitted":
        raise HTTPException(status_code=409, detail="already_submitted")
    if proposal.status != "generated":
        raise HTTPException(status_code=409, detail="generate_first")
    version = db.scalar(
        select(func.max(Document.version)).where(
            Document.proposal_id == proposal.id, Document.type == "proposal"
        )
    )
    if version is None:
        raise HTTPException(status_code=409, detail="generate_first")
    proposal.status = "submitted"
    proposal.submitted_version = version
    proposal.submitted_at = datetime.now(UTC)
    write_audit(db, user.id, "proposal.submitted", "Proposal", proposal.id, {"version": version})
    notify_admins(
        db,
        "proposal_submitted",
        f"New proposal to review: {proposal.title}",
        f"Version {version} was submitted.",
        f"/admin/review/{proposal.id}",
    )
    db.commit()
    db.refresh(proposal)
    return proposal


def decision_for_group(db: Session, proposal_id: int, user) -> Decision:
    ProposalService(db).get_for(proposal_id, user)  # members or admins; 404 otherwise
    decision = current_decision(db, proposal_id)
    if decision is None:
        raise HTTPException(status_code=404, detail="no_decision")
    return decision


# ── admin ────────────────────────────────────────────────────────────────────


def record(db: Session, proposal_id: int, data: DecisionCreate, admin) -> Decision:
    """The committee's decision on a submitted proposal (a new round after a revision)."""
    _admin_only(admin)
    proposal = _proposal(db, proposal_id)
    if proposal.status != "submitted":
        raise HTTPException(status_code=409, detail="not_submitted")
    earlier = current_decision(db, proposal.id)
    if earlier is not None:  # decision of an earlier round (e.g. a major revision)
        earlier.is_current = False
        db.flush()
    decision = Decision(
        proposal_id=proposal.id,
        decision=data.decision,
        comments=data.comments or None,
        conditions=data.conditions,
        version_reviewed=proposal.submitted_version,
        decided_by=admin.id,
    )
    db.add(decision)
    proposal.status = data.decision
    write_audit(
        db,
        admin.id,
        "decision.recorded",
        "Proposal",
        proposal.id,
        {"decision": data.decision, "version": proposal.submitted_version},
    )
    db.flush()
    sync_for_decision(db, proposal, decision, admin.id)
    _notify_decision(db, proposal, data.decision, corrected=False)
    db.commit()
    db.refresh(decision)
    return decision


def correct(db: Session, proposal_id: int, data: DecisionCorrect, admin) -> Decision:
    """Correct the current decision; the reason is required and both are kept."""
    _admin_only(admin)
    proposal = _proposal(db, proposal_id)
    old = current_decision(db, proposal.id)
    if old is None:
        raise HTTPException(status_code=404, detail="no_decision")
    if proposal.status != old.decision:
        # the group has already acted on it (e.g. generated a revised proposal)
        raise HTTPException(status_code=409, detail="proposal_changed_since_decision")
    old.is_current = False
    db.flush()
    new = Decision(
        proposal_id=proposal.id,
        decision=data.decision,
        comments=data.comments or None,
        conditions=data.conditions,
        version_reviewed=old.version_reviewed,
        corrects_id=old.id,
        reason=data.reason,
        decided_by=admin.id,
    )
    db.add(new)
    proposal.status = data.decision
    write_audit(
        db,
        admin.id,
        "decision.corrected",
        "Proposal",
        proposal.id,
        {"from": old.decision, "to": data.decision, "reason": data.reason},
    )
    db.flush()
    sync_for_decision(db, proposal, new, admin.id)
    _notify_decision(db, proposal, data.decision, corrected=True)
    db.commit()
    db.refresh(new)
    return new


def _notify_decision(db: Session, proposal: Proposal, decision: str, corrected: bool) -> None:
    labels = {
        "accepted": "accepted",
        "accepted_with_modifications": "accepted with modifications",
        "major_revision": "returned for a major revision",
        "disapproved": "not approved",
    }
    title = (
        f"The committee corrected its decision: {labels[decision]}"
        if corrected
        else f"Your proposal was {labels[decision]}"
    )
    notify_group(db, proposal.group_id, "decision", title, proposal.title, "/proposal")


def history(db: Session, proposal_id: int, admin) -> list[Decision]:
    _admin_only(admin)
    _proposal(db, proposal_id)
    return list(
        db.scalars(
            select(Decision).where(Decision.proposal_id == proposal_id).order_by(Decision.id.desc())
        )
    )


def queue(db: Session, admin, status: str | None = None, year: int | None = None) -> list[dict]:
    """Submitted and decided proposals with what the admin needs to pick one."""
    from app.models.category import Category
    from app.models.final_scope import FinalScope
    from app.models.group import Group
    from app.services.review_ai_service import latest_analysis, recommendation_for

    _admin_only(admin)
    statuses = (status,) if status else QUEUE_STATUSES
    query = select(Proposal).where(Proposal.status.in_(statuses))
    if year:
        query = query.where(Proposal.year == year)
    rows = []
    for p in db.scalars(query.order_by(Proposal.submitted_at.asc().nulls_last(), Proposal.id)):
        group = db.get(Group, p.group_id)
        scope = db.scalar(select(FinalScope).where(FinalScope.proposal_id == p.id))
        category = db.get(Category, scope.primary_category_id) if scope else None
        analysis = latest_analysis(db, p.id)
        rec = recommendation_for(db, p, analysis) if analysis else None
        decision = current_decision(db, p.id)
        rows.append(
            {
                "proposal_id": p.id,
                "title": p.title,
                "group_name": group.name if group else None,
                "year": p.year,
                "status": p.status,
                "submitted_at": p.submitted_at,
                "submitted_version": p.submitted_version,
                "score": float(analysis.score) if analysis else None,
                "band": analysis.band if analysis else None,
                "primary_category": category.name if category else None,
                "sdgs": sorted(s.number for s in scope.sdgs) if scope else [],
                "recommendation": rec.label if rec else None,
                "decision": decision.decision if decision else None,
                "decided_at": decision.created_at if decision else None,
            }
        )
    return rows
